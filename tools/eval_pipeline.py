import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# -*- coding: utf-8 -*-
"""Evaluate the two-stage pipeline the page actually runs:

  1. LSA cosine over every article -> top C candidates
  2. BM25 rescoring of those candidates (IDF from the global table)
  3. hybrid score = bm25_norm + alpha * cosine
"""
import json
import sys

import numpy as np

sys.path.insert(0, os.path.join(ROOT, 'tools'))
from retriever import Retriever, load
from ar_norm import tokenize

QS = json.load(open(os.path.join(ROOT, 'eval/questions.json'), encoding='utf-8'))
INL = [q for q in QS if q['gold']]

r = Retriever(load())
z = np.load(os.path.join(ROOT, 'corpus/semantic.npz'), allow_pickle=True)
D = z['docs'][:, :128]
T = z['terms'][:, :128]
VOCAB = {t: i for i, t in enumerate(z['vocab'].tolist())}
DOC_IDS = z['doc_ids'].tolist()
TEXT = {d['id']: d['text'] for d in r.docs}
DLEN = np.array([len(d['toks']) for d in r.docs], dtype=np.float32)
AVGDL = float(DLEN.mean())
K1, B = 1.2, 0.75


def idf_of(term):
    return r.idf(term)


def pipeline(q, alpha=1.0, C=400, k=5):
    base, extra, _ = r.expand(q)
    terms = [t for t in dict.fromkeys(base + extra) if t in VOCAB]
    if not terms:
        return []
    w = np.array([idf_of(t) for t in terms])
    w = w / (w.sum() or 1)
    v = (T[[VOCAB[t] for t in terms]] * w[:, None]).sum(axis=0)
    n = np.linalg.norm(v)
    if n == 0:
        return []
    v = v / n
    sem = D @ v
    cand = np.argsort(-sem)[:C]
    bm = np.zeros(len(cand), dtype=np.float32)
    qw = {}
    for t in base:
        qw[t] = qw.get(t, 0) + 1.0
    for t in extra:
        qw[t] = qw.get(t, 0) + 0.55
    for j, i in enumerate(cand):
        toks = tokenize(TEXT[DOC_IDS[i]])
        tf = {}
        for t in toks:
            if t in qw:
                tf[t] = tf.get(t, 0) + 1
        dl = len(toks) or 1
        s = 0.0
        for t, cnt in tf.items():
            idf = idf_of(t)
            s += qw[t] * idf * cnt * (K1 + 1) / (cnt + K1 * (1 - B + B * dl / AVGDL))
        bm[j] = s
    bmn = bm / (bm.max() or 1.0)
    total = bmn + alpha * sem[cand]
    order = np.argsort(-total)[:k]
    return [DOC_IDS[cand[j]] for j in order]


for alpha in (0.0, 0.5, 1.0, 1.5):
    h1 = h3 = h5 = 0
    mrr = 0.0
    for q in INL:
        ids = pipeline(q['q'], alpha=alpha)
        g = q['gold']
        if ids and ids[0] in g:
            h1 += 1
        if set(ids[:3]) & set(g):
            h3 += 1
        if set(ids[:5]) & set(g):
            h5 += 1
        mrr += next((1 / (i + 1) for i, x in enumerate(ids) if x in g), 0)
    n = len(INL)
    print(dict(alpha=alpha, r1=round(h1 / n, 3), r3=round(h3 / n, 3),
               r5=round(h5 / n, 3), mrr=round(mrr / n, 3)))
