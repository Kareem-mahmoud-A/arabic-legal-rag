from _root import ROOT
import json, sys
from ar_norm import normalize
arts = json.load(open(f'{ROOT}/corpus/articles.json', encoding='utf-8'))
law = sys.argv[1]
kws = sys.argv[2].split(',')
lim = int(sys.argv[3]) if len(sys.argv) > 3 else 8
for a in arts:
    if a['law_slug'] != law or a['kind'] != 'body':
        continue
    t = normalize(a['text'])
    if any(normalize(k) in t for k in kws):
        print(a['id'], '|', a['text'][:110].replace(chr(10), ' '))
