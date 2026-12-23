# -*- coding: utf-8 -*-
"""Merge every ingested law into one corpus, with a supersession map.

* Repeal clauses ("يلغى القانون رقم X لسنة Y") are mined from each law's opening
  articles to build old -> new edges, so a repealed law stays out of the index
  while a question about it can be pointed at its replacement.
* Curated metadata (gazette line, in-force date, short name) overrides the
  generic values for the laws that were verified by hand.
"""
import glob
import json
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import re

from ar_norm import normalize

MANIFEST = os.path.join(ROOT, 'corpus/manifest.json')
LAWS = os.path.join(ROOT, 'corpus/laws')
OUT = os.path.join(ROOT, 'corpus/articles_all.json')
MAP = os.path.join(ROOT, 'corpus/supersession.json')

CURATED = {
    'labour-2025': dict(slug='14-2025', short='قانون العمل', gazette='الجريدة الرسمية، العدد 18 (تابع)، 3 مايو 2025', in_force='2025-09-01'),
    'civil-1948': dict(slug='131-1948', short='القانون المدني', gazette='الجريدة الرسمية، العدد 108 مكرر، 29 يوليو 1948', in_force='1949-10-15'),
    'consumer-2018': dict(slug='181-2018', short='قانون حماية المستهلك', gazette='الجريدة الرسمية، 2018', in_force='2018-09-14'),
    'penal-1937': dict(slug='58-1937', short='قانون العقوبات', gazette='الجريدة الرسمية، 1937', in_force='1937-10-15'),
    'rent-1996': dict(slug='4-1996', short='قانون الإيجار', gazette='الجريدة الرسمية، 1996', in_force='1996-03-31'),
    'inheritance-1943': dict(slug='77-1943', short='قانون المواريث', gazette='الجريدة الرسمية، 1943؛ آخر تعديل بالقانون 219 لسنة 2017، العدد 52 مكرر (أ)، 30 ديسمبر 2017', in_force='1943-09-06'),
}

REPEAL = re.compile(r'ي\S{0,2}غ[يى]\s+(?:القانون|قانون)\s+(?:رقم\s+)?([0-9]{1,4})\s*لسن(?:ة|ه)\s*([0-9]{4})')


def load_laws():
    man = json.load(open(MANIFEST, encoding='utf-8'))['laws']
    out = []
    for slug, meta in man.items():
        path = os.path.join(LAWS, slug + '.json')
        if not os.path.exists(path):
            continue
        docs = json.load(open(path, encoding='utf-8'))
        out.append((slug, meta, docs))
    return out


def supersession(laws):
    """old 'num-year' -> list of new laws that repealed it"""
    edges = {}
    for slug, meta, docs in laws:
        head = ' '.join(d['text'] for d in docs)
        for num, year in REPEAL.findall(normalize(head)):
            key = f'{num}-{year}'
            if key != slug:
                edges.setdefault(key, []).append(slug)
    return edges


def main():
    laws = load_laws()
    edges = supersession(laws)
    repealed_by = {k: v for k, v in edges.items() if k in {s for s, _m, _d in laws}}
    articles = []
    law_rows = []
    for slug, meta, docs in laws:
        raw_title = meta.get('title') or ''
        raw_title = raw_title.split(' | ')[0]
        title = raw_title.split(' - ')[-1].strip() if ' - ' in raw_title else raw_title.strip()
        title = title or slug
        short = title
        cur = next((v for v in CURATED.values() if v['slug'] == slug), None)
        superseded = repealed_by.get(slug)
        law_rows.append(dict(
            slug=slug, short=(cur or {}).get('short') or short[:60],
            full=title or slug, gazette=(cur or {}).get('gazette') or (meta.get('last_amendment') or ''),
            in_force=(cur or {}).get('in_force', ''), as_of='2026-12-22',
            count=len(docs), repealed_articles=sum(1 for d in docs if d['status'] == 'repealed'),
            superseded_by=superseded or [], url=meta.get('url', ''),
        ))
        for d in docs:
            articles.append(dict(d, law_slug=slug, law=(cur or {}).get('short') or short[:60],
                                 law_full=title or slug,
                                 gazette=(cur or {}).get('gazette') or (meta.get('last_amendment') or ''),
                                 as_of='2026-12-22', source_url=meta.get('url', ''),
                                 law_status='repealed' if superseded else 'in_force'))
    json.dump(articles, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    json.dump(law_rows, open(os.path.join(ROOT, 'corpus/law_rows.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(repealed_by, open(MAP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    live = [a for a in articles if a['law_status'] == 'in_force' and a['status'] != 'repealed']
    print('laws', len(law_rows), '| articles', len(articles), '| in-force index', len(live))
    print('repealed laws detected', len(repealed_by), sorted(repealed_by)[:10])
    print('example supersessions', list(repealed_by.items())[:5])


if __name__ == '__main__':
    main()
