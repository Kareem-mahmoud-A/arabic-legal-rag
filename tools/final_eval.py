import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# -*- coding: utf-8 -*-
"""Final evaluation: retrieval quality, answer precision, refusal behaviour.

Run: python3 final_eval.py
Writes /workspace/legalrag/eval/results.json
"""
import json

from retriever import Retriever, load

QS = json.load(open(os.path.join(ROOT, 'eval/questions.json'), encoding='utf-8'))
TAU, TAU_LOW = 0.5, 0.28

r = Retriever(load())
rows = []
for q in QS:
    hits = r.search(q['q'], k=5)
    ids = [h[0]['id'] for h in hits]
    a = r.answer(q['q'], tau=TAU, tau_low=TAU_LOW)
    rec = dict(id=q['id'], q=q['q'], gold=q['gold'], top5=ids,
               coverage=a['coverage'], decision=a['decision'], reason=a['reason'],
               answered_id=(a.get('article') or {}).get('id'))
    if q['gold']:
        rec['hit1'] = bool(ids) and ids[0] in q['gold']
        rec['hit3'] = bool(set(ids[:3]) & set(q['gold']))
        rec['hit5'] = bool(set(ids[:5]) & set(q['gold']))
        rec['rr'] = next((1 / (i + 1) for i, x in enumerate(ids) if x in q['gold']), 0.0)
        rec['correct'] = rec['decision'] == 'answer' and rec['hit1']
        rec['answered'] = rec['decision'] in ('answer', 'tentative')
    rows.append(rec)

inl = [x for x in rows if x['gold']]
oos = [x for x in rows if not x['gold']]
n = len(inl)
conf = [x for x in inl if x['decision'] == 'answer']
summary = dict(
    corpus_articles=r.N,
    eval_questions=len(QS), in_corpus=n, out_of_corpus=len(oos),
    recall_at_1=round(sum(x['hit1'] for x in inl) / n, 3),
    recall_at_3=round(sum(x['hit3'] for x in inl) / n, 3),
    recall_at_5=round(sum(x['hit5'] for x in inl) / n, 3),
    mrr=round(sum(x['rr'] for x in inl) / n, 3),
    confident_answers=len(conf),
    confident_precision=round(sum(x['hit1'] for x in conf) / len(conf), 3) if conf else None,
    recall_at_1_when_confident=round(sum(x['hit1'] for x in conf) / len(conf), 3) if conf else None,
    coverage_of_in_corpus=round(sum(x['answered'] for x in inl) / n, 3),
    refuse_rate_in_corpus=round(sum(x['decision'] == 'refuse' for x in inl) / n, 3),
    refuse_rate_out_of_corpus=round(sum(x['decision'] == 'refuse' for x in oos) / max(1, len(oos)), 3),
    tau=TAU, tau_low=TAU_LOW,
)
print(json.dumps(summary, ensure_ascii=False, indent=1))
json.dump(dict(summary=summary, rows=rows),
          open(os.path.join(ROOT, 'eval/results.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)

print('\n--- in-corpus questions answered wrongly ---')
for x in inl:
    if x['decision'] == 'answer' and not x['hit1']:
        print(f"{x['id']:4} cov={x['coverage']:.2f} gold={x['gold'][0]:20} got={x['answered_id']}")
print('\n--- in-corpus refused ---')
for x in inl:
    if x['decision'] == 'refuse':
        print(f"{x['id']:4} cov={x['coverage']:.2f} gold={x['gold'][0]}")
print('\n--- out-of-corpus not refused ---')
for x in oos:
    if x['decision'] != 'refuse':
        print(f"{x['id']:4} {x['decision']} cov={x['coverage']:.2f} got={x['answered_id']}")
