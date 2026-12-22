from _root import ROOT
import json, re, sys
from ar_norm import normalize
arts = json.load(open(f'{ROOT}/corpus/articles.json', encoding='utf-8'))
kw = sys.argv[1]
slug = sys.argv[2] if len(sys.argv) > 2 else None
n = int(sys.argv[3]) if len(sys.argv) > 3 else 6
hits = []
for a in arts:
    if slug and a['law_slug'] != slug:
        continue
    t = normalize(a['text'])
    k = normalize(kw)
    if k in t:
        hits.append((len(t), a))
hits.sort(key=lambda x: x[0])
for _, a in hits[:n]:
    print(a['id'], '|', a['text'][:160].replace(chr(10), ' '))
print('total hits', len(hits))
