import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# -*- coding: utf-8 -*-
"""Build the semantic layer: TF-IDF -> truncated SVD (LSA) over article stems.

Writes corpus/semantic.npz with:
  docs   (n_docs x k) float32  LSA document vectors (row-normalised)
  terms  (n_terms x k) float32 LSA term vectors (row-normalised)
  vocab  the stem list for the term matrix
  doc_ids the article id per row, in order
"""
import json
import sys

import numpy as np
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, os.path.join(ROOT, 'tools'))
from ar_norm import tokenize

ART = os.path.join(ROOT, 'corpus/articles_all.json')
OUT = os.path.join(ROOT, 'corpus/semantic.npz')
K = 160
MIN_DF = 2

docs = [a for a in json.load(open(ART, encoding='utf-8'))
        if a['status'] != 'repealed' and a.get('law_status') != 'repealed']
print('docs', len(docs))

texts = []
for a in docs:
    toks = tokenize(a['text'])
    toks += tokenize(a['law_full'])[:6]
    texts.append(' '.join(toks))

vec = TfidfVectorizer(analyzer='word', token_pattern=r'\S+', min_df=MIN_DF,
                      sublinear_tf=True, norm='l2')
X = vec.fit_transform(texts)
print('tfidf', X.shape, 'nnz', X.nnz)

svd = TruncatedSVD(n_components=K, random_state=0, algorithm='randomized', n_iter=5)
D = svd.fit_transform(X).astype(np.float32)
print('svd done, explained', round(float(svd.explained_variance_ratio_.sum()), 3))

T = svd.components_.T.astype(np.float32)          # (n_terms x k)


def rownorm(M):
    n = np.linalg.norm(M, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return M / n


D = rownorm(D)
T = rownorm(T)

np.savez_compressed(OUT, docs=D, terms=T,
                    vocab=np.array(vec.get_feature_names_out(), dtype=object),
                    doc_ids=np.array([a['id'] for a in docs], dtype=object))
print('saved', OUT, 'docs', D.shape, 'terms', T.shape)
