from _root import ROOT
import json
from retriever import Retriever, load
QS = json.load(open(f'{ROOT}/eval/questions.json', encoding='utf-8'))
r = Retriever(load())
inl = [q for q in QS if q['gold']]
oos = [q for q in QS if not q['gold']]
cache = {}
for q in QS:
    hits = r.search(q['q'], k=5)
    ids = [h[0]['id'] for h in hits]
    s1 = hits[0][1] if hits else 0
    s2 = hits[1][1] if len(hits) > 1 else 1e-9
    cache[q['id']] = dict(ids=ids, cov=hits[0][2] if hits else 0, ratio=s1 / max(s2, 1e-9),
                          oos=bool(r.out_of_scope(q['q'])), gold=q['gold'])
print(f"{'tau':>4} {'ratio':>5} {'conf':>4} {'prec':>5} {'cov':>5} {'oosref':>6}")
best = []
for tau in [0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
    for ratio in [1.0, 1.1, 1.25, 1.5]:
        conf = [c for c in cache.values() if c['gold'] and not c['oos'] and c['cov'] >= tau and c['ratio'] >= ratio]
        prec = sum(1 for c in conf if c['gold'][0] == c['ids'][0]) / len(conf) if conf else 0
        oosref = sum(1 for c in cache.values() if not c['gold'] and c['oos']) / len(oos)
        print(f"{tau:4.1f} {ratio:5.2f} {len(conf):4d} {prec:5.2f} {len(conf)/len(inl):5.2f} {oosref:6.2f}")
        best.append((round(prec, 2), round(len(conf) / len(inl), 2), tau, ratio, round(oosref, 2)))
print()
for b in sorted(best, key=lambda x: (-x[0], -x[1]))[:6]:
    print(b)
