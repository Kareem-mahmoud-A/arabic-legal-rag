import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# -*- coding: utf-8 -*-
"""Retrieval + extractive answering over the article-level corpus.

Design notes
------------
* Documents are unigrams + adjacent bigrams of Arabic-normalised stems, scored
  with BM25. A small expansion dictionary maps Egyptian colloquial wording onto
  statutory vocabulary, and a soft prior favours the law a question is about.
* The answering layer is *extractive only*: it returns the verbatim article text
  with its citation, or it refuses. It never paraphrases, so it cannot invent a
  provision.
* Refusal uses two signals on the query's own (non-expanded) terms:
  IDF-weighted coverage of the top article, and whether the rarest query term
  appears at all.
"""
import json
import math
import re
from collections import Counter, defaultdict

from ar_norm import normalize, tokenize, SYNONYMS, LAW_HINTS, OUT_OF_SCOPE, INHERITANCE_TERMS

K1, B = 1.2, 0.75
BIGRAM_W = 0.3


def terms_of(text, bigrams=True):
    uni = tokenize(text)
    if not bigrams:
        return uni
    out = list(uni)
    for a, b in zip(uni, uni[1:]):
        out.append(a + '_' + b)
    return out


class Retriever:
    def __init__(self, articles, drop_repealed=True, bigram_w=BIGRAM_W, lead_w=0.9, law_w=0.12,
                 key_pen=1.0, lead_bigram_mult=3.0):
        self.key_pen = key_pen
        self.lead_bigram_mult = lead_bigram_mult
        self.bigram_w = bigram_w
        self.lead_w = lead_w
        self.law_w = law_w
        self.docs = []
        for a in articles:
            if drop_repealed and (a['status'] == 'repealed' or a.get('law_status') == 'repealed'):
                continue
            toks = terms_of(a['text'])
            toks += terms_of(a['law'] + ' ' + a['law'], bigrams=False)
            if not toks:
                continue
            self.docs.append(dict(a, toks=toks))
        self.N = len(self.docs)
        self.df = Counter()
        self.tf = []
        for d in self.docs:
            c = Counter(d['toks'])
            self.tf.append(c)
            self.df.update(c.keys())
        self.avgdl = sum(len(d['toks']) for d in self.docs) / max(1, self.N)
        self.lead = [set(terms_of(d['text'][:120])) for d in self.docs]
        self.postings = defaultdict(list)
        for i, c in enumerate(self.tf):
            for t, f in c.items():
                self.postings[t].append((i, f))
        self.by_id = {d['id']: i for i, d in enumerate(self.docs)}
        # law prior: the law's own title words (works for every ingested law),
        # plus the hand-written topical hints for the curated laws.
        self.law_tokens = {}
        for d in self.docs:
            self.law_tokens.setdefault(d['law_slug'], set(tokenize(d['law_full'])))
        for k, v in LAW_HINTS.items():
            self.law_tokens.setdefault(k, set()).update(tokenize(v))
        self.title_tokens = {}
        for d in self.docs:
            self.title_tokens.setdefault(
                d['law_slug'], set(tokenize(d['law_full'] + ' ' + d['law'])))

    def idf(self, term):
        n = self.df.get(term, 0)
        return math.log(1 + (self.N - n + 0.5) / (n + 0.5))

    # ------------------------------------------------------------------ query
    def expand(self, q):
        norm = normalize(q)
        base = tokenize(q)
        extra, used = [], []
        for phrase in sorted(SYNONYMS, key=len, reverse=True):
            if phrase in norm:
                add = tokenize(SYNONYMS[phrase])
                extra += add
                used.append(phrase)
        return base, extra, used

    def article_query(self, q):
        norm = normalize(q)
        m = re.search(r'(?:ال)?ماده\s*(\d{1,4})', norm)
        if not m:
            return None
        num = int(m.group(1))
        qt = set(tokenize(q))
        best, best_hit = None, 0
        for slug, toks in self.title_tokens.items():
            hit = len(qt & toks)
            if hit > best_hit:
                best, best_hit = slug, hit
        return (best or '*', num)

    def inheritance_intent(self, q):
        norm = normalize(q)
        return any(t in norm for t in INHERITANCE_TERMS)

    def out_of_scope(self, q):
        """Topic this corpus does not cover, if the question names one.

        Matching is on normalised stems, so "رخصة قيادة" still matches
        "قيادة العربية من غير رخصة".
        """
        qt = set(tokenize(q))
        hits = []
        for phrase, label in OUT_OF_SCOPE.items():
            need = set(tokenize(phrase))
            if need and need <= qt:
                hits.append((len(need), label))
        if not hits:
            return None
        hits.sort(reverse=True)
        return hits[0][1]

    def search(self, q, k=5):
        base, extra, _ = self.expand(q)
        if not base and not extra:
            return []
        qw = defaultdict(float)
        for t in base:
            qw[t] += 1.0
        for t in terms_of(' '.join(base)):          # query bigrams
            if '_' in t:
                qw[t] += self.bigram_w
        for t in extra:
            qw[t] += 0.55
        scores = defaultdict(float)
        for t, w in qw.items():
            plist = self.postings.get(t)
            if not plist:
                continue
            idf = self.idf(t)
            for i, f in plist:
                dl = len(self.docs[i]['toks'])
                denom = f + K1 * (1 - B + B * dl / self.avgdl)
                scores[i] += w * idf * f * (K1 + 1) / denom
        # lead boost: the opening sentence of an article usually states the rule
        for t, w in qw.items():
            plist = self.postings.get(t)
            if not plist:
                continue
            idf = self.idf(t)
            for i, _f in plist:
                if t in self.lead[i]:
                    mult = 3.0 if '_' in t else 1.0   # the query's own phrase in the opening sentence
                    scores[i] += self.lead_w * mult * w * idf
        # the article that answers "what is X" usually names X in its opening sentence
        uni = [t for t in dict.fromkeys(base + extra) if '_' not in t and self.df.get(t)]
        key = max(uni, key=lambda t: self.idf(t)) if uni else None
        if key:
            for i in list(scores):
                if key not in self.lead[i]:
                    scores[i] *= self.key_pen
        qt = set(base) | set(extra)
        for i in scores:
            slug = self.docs[i]['law_slug']
            aff = len(qt & self.law_tokens.get(slug, set()))
            if aff:
                scores[i] *= 1 + self.law_w * min(aff, 4)
        ranked = sorted(scores.items(), key=lambda x: -x[1])[:k]
        return [(self.docs[i], s) + self.signals(base, extra, i) for i, s in ranked]

    def signals(self, base, extra, i):
        """(coverage of the query's own terms, rarest query term present?)"""
        c = self.tf[i]
        core = [t for t in dict.fromkeys(list(base) + list(extra)) if self.df.get(t)]
        if not core:
            return 0.0, False
        w = {t: self.idf(t) for t in core}
        total = sum(w.values())
        cov = sum(w[t] for t in core if t in c) / total if total else 0.0
        rarest = max(core, key=lambda t: w[t])
        return cov, (rarest in c)

    # ----------------------------------------------------------------- answer
    def answer(self, q, k=4, tau=0.5, tau_low=0.28, min_ratio=1.1, require_rare=True):
        res = self._answer(q, k, tau, tau_low, min_ratio, require_rare)
        inh = self.inheritance_intent(q) or (
            res.get('article') and res['article']['law_slug'] == 'inheritance-1943')
        if inh:
            res['notice'] = 'inheritance'
        return res

    def _answer(self, q, k, tau, tau_low, min_ratio, require_rare):
        """Three outcomes: answer (confident), tentative (nearest article, flagged), refuse."""
        direct = self.article_query(q)
        if direct:
            slug, num = direct
            for d in self.docs:
                if d['kind'] == 'body' and d['article'] == num:
                    if slug == '*' or d['law_slug'] == slug:
                        return dict(decision='answer', reason='explicit article reference',
                                    article=d, coverage=1.0, alternates=[])
        oos = self.out_of_scope(q)
        hits = self.search(q, k=k)
        if oos:
            return dict(decision='refuse', reason='out_of_scope', topic=oos, article=None,
                        coverage=round(hits[0][2], 3) if hits else 0.0, alternates=[])
        if not hits:
            return dict(decision='refuse', reason='no term matched', article=None,
                        coverage=0.0, alternates=[])
        top, score, cov, rare = hits[0]
        alts = [h[0] for h in hits[1:3]]
        ratio = score / max(hits[1][1] if len(hits) > 1 else 1e-9, 1e-9)
        if cov >= tau and ratio >= min_ratio and (rare or not require_rare):
            return dict(decision='answer', reason='retrieved', article=top, score=round(score, 2),
                        coverage=round(cov, 3), alternates=alts)
        if cov >= tau_low:
            reason = 'close call' if cov >= tau else 'weak match'
            return dict(decision='tentative', reason=reason, article=top, score=round(score, 2),
                        coverage=round(cov, 3), alternates=alts)
        return dict(decision='refuse', reason='weak match', article=None, coverage=round(cov, 3),
                    best=top, alternates=alts)

    @staticmethod
    def cite(a):
        if a['kind'] == 'issuing':
            return f"{a['article_label']} من {a['law_full']}"
        return f"المادة {a['article_label']} من {a['law_full']}"


def load(path=os.path.join(ROOT, 'corpus/articles_all.json')):
    return json.load(open(path, encoding='utf-8'))


if __name__ == '__main__':
    import sys
    r = Retriever(load())
    print('docs', r.N, 'avgdl', round(r.avgdl, 1), 'vocab', len(r.postings))
    for q in sys.argv[1:]:
        a = r.answer(q)
        print('\nQ:', q)
        if a['decision'] == 'answer':
            print('  ->', Retriever.cite(a['article']), '| cov', a['coverage'])
            print('  ', a['article']['text'][:180].replace('\n', ' '))
        else:
            print('  REFUSE', a['reason'], 'cov', a.get('coverage'),
                  '| best:', (a.get('best') or {}).get('id'))
