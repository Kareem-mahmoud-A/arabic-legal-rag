import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# -*- coding: utf-8 -*-
"""Measure a hybrid BM25 + LSA retriever against the BM25 baseline on the dev set."""
import json
import sys

import numpy as np

sys.path.insert(0, os.path.join(ROOT, 'tools'))
from retriever import Retriever, load
from ar_norm import tokenize

QS = json.load(open(os.path.join(ROOT, 'eval/questions.json'), encoding='utf-8'))
INL = [q for q in QS if q['gold']]
OOS = [q for q in QS if not q['gold']]

r = Retriever(load())
print('bm25 index', r.N)

z = np.load(os.path.join(ROOT, 'corpus/semantic.npz'), allow_pickle=True)
D = z['docs']
T = z['terms']
VOCAB = {t: i for i, t in enumerate(z['vocab'].tolist())}
DOC_IDS = z['doc_ids'].tolist()
ROW = {did: i for i, did in enumerate(DOC_IDS)}
# align BM25 doc order to semantic row order
assert len(r.docs) == len(DOC_IDS), (len(r.docs), len(DOC_IDS))
print('semantic docs', D.shape)


def qvec(q):
    base, extra, _ = r.expand(q)
    idx = [VOCAB[t] for t in dict.fromkeys(base + extra) if t in VOCAB]
    if not idx:
        return None
    v = T[idx].mean(axis=0)
    n = np.linalg.norm(v)
    return v / n if n else None


def hybrid(q, alpha, k=5):
    hits = r.search(q, k=len(r.docs))
    if not hits:
        return []
    bm = np.zeros(len(DOC_IDS))
    for doc, score, cov, rare in hits:
        bm[ROW[doc['id']]] = score
    top = bm.max() or 1.0
    bm = bm / top
    v = qvec(q)
    sem = D @ v if v is not None else np.zeros(len(DOC_IDS))
    total = bm + alpha * sem
    order = np.argsort(-total)[:k]
    return [DOC_IDS[i] for i in order]


def score(alpha):
    h1 = h3 = h5 = 0
    mrr = 0.0
    for q in INL:
        ids = hybrid(q['q'], alpha, 5)
        if ids and ids[0] in q['gold']:
            h1 += 1
        if set(ids[:3]) & set(q['gold']):
            h3 += 1
        if set(ids[:5]) & set(q['gold']):
            h5 += 1
        mrr += next((1 / (i + 1) for i, x in enumerate(ids) if x in q['gold']), 0)
    n = len(INL)
    return dict(alpha=alpha, r1=round(h1 / n, 3), r3=round(h3 / n, 3),
                r5=round(h5 / n, 3), mrr=round(mrr / n, 3))


print('BM25 baseline:', score(0.0))
for a in [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]:
    print(json.dumps(score(a)))
