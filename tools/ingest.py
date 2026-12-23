# -*- coding: utf-8 -*-
"""Batch ingestion of Egyptian statutes from the law library.

Discovery: the site's sitemap lists every /law-library/law-<num>-<year> page.
Each page is fetched once, parsed to article level, validated, and recorded in
corpus/manifest.json so a later run resumes instead of restarting.

The statute text itself is not copyrightable in Egypt (Law 82/2002, art. 141);
only the raw article text is taken, never a publisher's compilation or notes.
"""
import json
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import re
import sys
import time
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(ROOT, 'tools'))
from extract import totext, segments

RAW = os.path.join(ROOT, 'raw')
LAWS_DIR = os.path.join(ROOT, 'corpus/laws')
MANIFEST = os.path.join(ROOT, 'corpus/manifest.json')
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'

os.makedirs(LAWS_DIR, exist_ok=True)
LOCK = threading.Lock()


def load_manifest():
    if os.path.exists(MANIFEST):
        return json.load(open(MANIFEST, encoding='utf-8'))
    return {'laws': {}, 'updated': ''}


def save_manifest(m):
    with LOCK:
        snapshot = json.loads(json.dumps(m))
    m = snapshot
    m['updated'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    m['laws_ingested'] = sum(1 for v in m['laws'].values() if v['status'] == 'ok')
    m['articles'] = sum(v.get('articles', 0) for v in m['laws'].values())
    tmp = MANIFEST + '.tmp'
    json.dump(m, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, MANIFEST)


def fetch(url, path, timeout=40):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    open(path, 'wb').write(data)
    return len(data)


def page_meta(text):
    """Pull the page's own claims: title line, article range, last amendment."""
    title = re.search(r'(قانون رقم [^\n]{0,120})', text)
    amend = re.search(r'آخر تعديل[^\n]{0,90}', text)
    claim = re.search(r'([0-9]{1,4})\s*مادة بنصها', text)
    repealed = bool(re.search(r'\n\s*(?:ملغى|ملغاة|قانون ملغى)', text[:4000])) or ('ملغى' in (title.group(1) if title else ''))
    return dict(title=(title.group(1).strip() if title else ''),
                last_amendment=(amend.group(0).strip() if amend else ''),
                claimed_articles=(int(claim.group(1)) if claim else None),
                repealed_flag=repealed)


def ingest_one(slug, url, m):
    rec = m['laws'].get(slug, {})
    if rec.get('status') == 'ok':
        return slug, 'skipped'
    path = os.path.join(RAW, f'lib_{slug}.html')
    try:
        if not os.path.exists(path) or os.path.getsize(path) < 5000:
            fetch(url, path)
        t = totext(path)
        cut = t.find('\nتصفح كل القوانين')
        if cut > 5000:
            t = t[:cut]
        segs, n = segments(t)
        meta = page_meta(t)
        if n < 2 or len(t) < 800:
            with LOCK:
                m['laws'][slug] = dict(url=url, status='empty', segments=n, chars=len(t),
                                       fetched=time.strftime('%Y-%m-%d'))
            return slug, 'empty'
        docs = []
        first_digit = next((i for i, s in enumerate(segs) if re.match(r'^\d', s[0])), 0)
        used = {}
        for i, (lab, body) in enumerate(segs):
            body = re.sub(r'\s*\n\s*', '\n', body).strip()
            if len(body) < 3:
                continue
            if i < first_digit:
                aid = f'{slug}:i{i+1}'
                kind = 'issuing'
                label = f'مادة الإصدار {i+1}'
                num = i + 1
            else:
                num, rep = _num(lab)
                if num is None:
                    continue
                used[num] = used.get(num, 0) + 1
                suf = '' if used[num] == 1 else ('m' if used[num] == 2 else f'm{used[num]-1}')
                aid = f'{slug}:{num}{suf}'
                kind = 'body'
                label = f'{num}' + (' مكرر' if rep else '')
            status = 'repealed' if re.match(r'^\(?\s*ملغا', body) else 'in_force'
            docs.append(dict(id=aid, kind=kind, article=num, article_label=label,
                             status=status, text=body))
        json.dump(docs, open(os.path.join(LAWS_DIR, slug + '.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, separators=(',', ':'))
        rec_ok = dict(url=url, status='ok', segments=n, articles=len(docs),
                               repealed=sum(1 for d in docs if d['status'] == 'repealed'),
                               chars=len(t), title=meta['title'],
                               last_amendment=meta['last_amendment'],
                               claimed_articles=meta['claimed_articles'],
                               fetched=time.strftime('%Y-%m-%d'))
        with LOCK:
            m['laws'][slug] = rec_ok
        return slug, 'ok'
    except Exception as e:
        with LOCK:
            m['laws'][slug] = dict(url=url, status='failed', error=str(e)[:200],
                                   fetched=time.strftime('%Y-%m-%d'))
        return slug, 'failed'


WORDS = {'الأولى': 1, 'الاولى': 1, 'الثانية': 2, 'الثالثة': 3, 'الرابعة': 4, 'الخامسة': 5,
         'السادسة': 6, 'السابعة': 7, 'الثامنة': 8, 'التاسعة': 9, 'العاشرة': 10,
         'الحادية عشرة': 11, 'الثانية عشرة': 12, 'الثالثة عشرة': 13, 'الرابعة عشرة': 14,
         'الخامسة عشرة': 15, 'الحادية عشر': 11, 'الثانية عشر': 12, 'الثالثة عشر': 13,
         'الرابعة عشر': 14, 'الخامسة عشر': 15, 'السادسة عشر': 16}


def _num(label):
    lab = label.strip().replace('مكررًا', 'مكررا').replace('مكرراً', 'مكررا')
    m = re.match(r'^(\d+)', lab)
    if m:
        return int(m.group(1)), ('مكرر' in lab)
    for w in sorted(WORDS, key=len, reverse=True):
        if lab.startswith(w):
            return WORDS[w], ('مكرر' in lab)
    return None, False


def main():
    urls = [u.strip() for u in open(f'{RAW}/sitemap_urls.txt', encoding='utf-8')]
    law_urls = [u for u in urls if '/law-library/law-' in u]
    m = load_manifest()
    todo = []
    for u in law_urls:
        slug = u.rsplit('/law-', 1)[-1]
        if m['laws'].get(slug, {}).get('status') == 'ok':
            continue
        todo.append((slug, u))
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    todo = todo[:limit]
    print(f'discovered {len(law_urls)} law pages; ingesting {len(todo)}')
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i, (slug, res) in enumerate(ex.map(lambda a: ingest_one(a[0], a[1], m), todo), 1):
            if i % 10 == 0:
                save_manifest(m)
                print(f'  {i}/{len(todo)} {slug} {res} ({time.time()-t0:.0f}s)')
    save_manifest(m)
    ok = [v for v in m['laws'].values() if v['status'] == 'ok']
    print(f'done: {len(ok)} laws, {sum(v["articles"] for v in ok)} articles, '
          f'{len([v for v in m["laws"].values() if v["status"]=="empty"])} empty, '
          f'{len([v for v in m["laws"].values() if v["status"]=="failed"])} failed')


if __name__ == '__main__':
    main()
