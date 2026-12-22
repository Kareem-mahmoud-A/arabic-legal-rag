from _root import ROOT
# -*- coding: utf-8 -*-
"""Build the article-level corpus from source HTML (statute text only).

Structural checks: monotonic numbering, empty bodies, duplicate ids.
Issuing articles (مواد الإصدار, numbered in words) are separated from the
body articles (numbered in digits) so ids cannot collide.
"""
import re, html, json, os, collections

RAW = f'{ROOT}/raw'
OUT = f'{ROOT}/corpus'
DIG = {ord(c): str(i) for i, c in enumerate('٠١٢٣٤٥٦٧٨٩')}
DIG.update({ord(c): str(i) for i, c in enumerate('۰۱۲۳۴۵۶۷۸۹')})

LAWS = [
    dict(slug='labour-2025', file='has_14-2025.html', num='14', year='2025',
         short='قانون العمل',
         full='قانون رقم 14 لسنة 2025 بإصدار قانون العمل',
         gazette='الجريدة الرسمية، العدد 18 (تابع)، 3 مايو 2025',
         in_force='2025-09-01', as_of='2026-12-22',
         official_pdf='https://gafiadmin.gafi.gov.eg/media/jz4bqksd/',
         source_url='https://alhasswalawfirm.com/law-library/law-14-2025',
         note='يحل محل قانون العمل 12 لسنة 2003 الملغى'),
    dict(slug='civil-1948', file='has_civil.html', num='131', year='1948',
         short='القانون المدني',
         full='قانون رقم 131 لسنة 1948 بإصدار القانون المدني',
         gazette='الجريدة الرسمية، العدد 108 مكرر، 29 يوليو 1948',
         in_force='1949-10-15', as_of='2026-12-22',
         official_pdf='https://portal.eta.gov.eg/sites/default/files/2024-10/law-131-1948.pdf',
         source_url='https://alhasswalawfirm.com/law-library/law-131-1948',
         note=''),
    dict(slug='consumer-2018', file='has_181-2018.html', num='181', year='2018',
         short='قانون حماية المستهلك',
         full='قانون رقم 181 لسنة 2018 بإصدار قانون حماية المستهلك',
         gazette='الجريدة الرسمية، 2018',
         in_force='2018-09-14', as_of='2026-12-22',
         official_pdf='',
         source_url='https://alhasswalawfirm.com/law-library/law-181-2018',
         note=''),
    dict(slug='penal-1937', file='has_58-1937.html', num='58', year='1937',
         short='قانون العقوبات',
         full='قانون رقم 58 لسنة 1937 بإصدار قانون العقوبات',
         gazette='الجريدة الرسمية، 1937',
         in_force='1937-10-15', as_of='2026-12-22',
         official_pdf='',
         source_url='https://alhasswalawfirm.com/law-library/law-58-1937',
         note='معدل بتعديلات متفرقة'),
    dict(slug='rent-1996', file='has_4-1996.html', num='4', year='1996',
         short='قانون الإيجار',
         full='قانون رقم 4 لسنة 1996 بشأن سريان أحكام القانون المدني على الإيجارات',
         gazette='الجريدة الرسمية، 1996',
         in_force='1996-03-31', as_of='2026-12-22',
         official_pdf='',
         source_url='https://alhasswalawfirm.com/law-library/law-4-1996',
         note=''),
]

WORDS = {'الأولى':1,'الاولى':1,'الثانية':2,'الثالثة':3,'الرابعة':4,'الخامسة':5,'السادسة':6,
         'السابعة':7,'الثامنة':8,'التاسعة':9,'العاشرة':10,'الحادية عشرة':11,'الثانية عشرة':12,
         'الثالثة عشرة':13,'الرابعة عشرة':14,'الخامسة عشرة':15,
         'الحادية عشر':11,'الثانية عشر':12,'الثالثة عشر':13,'الرابعة عشر':14,
         'الخامسة عشر':15,'السادسة عشر':16}

MARK = re.compile(r'(?m)^\s*(?:ال)?مادة\s*\(\s*([^)\n]{1,25}?)\s*\)\s*$')


def totext(path):
    s = open(path, encoding='utf-8', errors='replace').read()
    s = re.sub(r'<script.*?</script>|<style.*?</style>', '', s, flags=re.S)
    s = re.sub(r'<br\s*/?>|</p>|</div>|</h[1-6]>|</li>', '\n', s)
    t = html.unescape(re.sub(r'<[^>]+>', ' ', s))
    t = t.translate(DIG)
    t = re.sub(r'[ \t\u00a0\u200f\u200e]+', ' ', t)
    t = re.sub(r'\n[ \t]*\n+', '\n', t)
    return t.strip()


def art_no(label):
    lab = label.strip().replace('مكررًا', 'مكررا').replace('مكرراً', 'مكررا')
    m = re.match(r'^(\d+)', lab)
    if m:
        return int(m.group(1)), ('مكرر' in lab)
    for w in sorted(WORDS, key=len, reverse=True):
        if lab.startswith(w):
            return WORDS[w], ('مكرر' in lab)
    return None, False


def clean_body(b):
    b = b.strip()
    b = re.sub(r'\s*\n\s*', '\n', b)
    b = re.sub(r'[ \t]{2,}', ' ', b)
    return b.strip()


def build():
    out, report = [], []
    for law in LAWS:
        t = totext(os.path.join(RAW, law['file']))
        for cut in ('\nتصفح كل القوانين', 'قانون رقم 13 لسنة 2024 المادة 1-83'):
            i = t.find(cut)
            if i > 10000:
                t = t[:i]
        ms = list(MARK.finditer(t))
        segs = []
        for i, m in enumerate(ms):
            end = ms[i+1].start() if i+1 < len(ms) else len(t)
            lab = m.group(1).strip()
            n, rep = art_no(lab)
            body = clean_body(t[m.end():end])
            if n is None or len(body) < 3:
                continue
            segs.append(dict(label=lab, n=n, repeat=rep, body=body))
        # first segment numbered with digits -> body start; earlier word-numbered = issuing articles
        first_digit = next((i for i, s in enumerate(segs) if re.match(r'^\d', s['label'])), None)
        if first_digit is None:
            first_digit = 0  # no digit-numbered body: every segment is a body article
        used = collections.Counter()
        for i, s in enumerate(segs):
            issuing = first_digit is not None and i < first_digit
            if issuing:
                aid = f"{law['slug']}:i{s['n']}"
                kind = 'issuing'
                label = f"مادة الإصدار {s['n']}"
            else:
                used[s['n']] += 1
                suf = '' if used[s['n']] == 1 else ('m' if used[s['n']] == 2 else f'm{used[s["n"]]-1}')
                aid = f"{law['slug']}:{s['n']}{suf}"
                kind = 'body'
                label = f"{s['n']}" + (' مكرر' if s['repeat'] else '')
            status = 'repealed' if re.match(r'^\(?\s*ملغا', s['body']) else 'in_force'
            out.append(dict(
                id=aid, kind=kind, law_slug=law['slug'], law=law['short'],
                law_full=law['full'], law_num=law['num'], law_year=law['year'],
                article=s['n'], article_label=label, status=status, text=s['body'],
                gazette=law['gazette'], in_force=law['in_force'], as_of=law['as_of'],
                source_url=law['source_url'], note=law['note']))
        nums = [s['n'] for i, s in enumerate(segs) if first_digit is not None and i >= first_digit]
        seen = set(nums)
        gaps = [x for x in range(1, max(nums) + 1) if x not in seen] if nums else []
        report.append(dict(slug=law['slug'], short=law['short'], segments=len(segs),
                           body_articles=len(nums), issuing=len(segs) - len(nums),
                           min=min(nums) if nums else None, max=max(nums) if nums else None,
                           missing=len(gaps), missing_sample=gaps[:8]))

    ids = [a['id'] for a in out]
    assert len(ids) == len(set(ids)), [k for k, v in collections.Counter(ids).items() if v > 1]
    for a in out:
        assert a['text'] and len(a['text']) > 2, a['id']
    json.dump(out, open(f'{OUT}/articles.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    json.dump(report, open(f'{OUT}/report.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    print('total', len(out), 'chars', sum(len(a['text']) for a in out),
          'repealed', sum(1 for a in out if a['status'] == 'repealed'))


if __name__ == '__main__':
    build()
