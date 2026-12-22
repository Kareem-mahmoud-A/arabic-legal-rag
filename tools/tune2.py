from _root import ROOT
import itertools, json
from retriever import Retriever, load
QS = json.load(open(f'{ROOT}/eval/questions.json', encoding='utf-8'))
arts = load()
inl = [q for q in QS if q['gold']]
best = []
for bw, lw, laww in itertools.product([0.0, 0.15, 0.3], [0.9, 1.4, 2.0], [0.12, 0.2, 0.3]):
    r = Retriever(arts, bigram_w=bw, lead_w=lw, law_w=laww)
    h1 = h3 = h5 = 0
    mrr = 0
    for q in inl:
        ids = [x[0]['id'] for x in r.search(q['q'], k=5)]
        if ids and ids[0] in q['gold']:
            h1 += 1
        if set(ids[:3]) & set(q['gold']):
            h3 += 1
        if set(ids[:5]) & set(q['gold']):
            h5 += 1
        mrr += next((1 / (i + 1) for i, x in enumerate(ids) if x in q['gold']), 0)
    n = len(inl)
    best.append((round(h1 / n, 3), round(h3 / n, 3), round(h5 / n, 3), round(mrr / n, 3), bw, lw, laww))
best.sort(reverse=True)
for b in best[:8]:
    print(b)
