from _root import ROOT
# -*- coding: utf-8 -*-
"""Evaluation harness: retrieval quality and refusal behaviour."""
import json
import sys

from retriever import Retriever, load

QS = json.load(open(f'{ROOT}/eval/questions.json', encoding='utf-8'))


def verify(r):
    """Print each gold article so a human can check the label is right."""
    bad = []
    for q in QS:
        if not q['gold']:
            continue
        for g in q['gold']:
            i = r.by_id.get(g)
            if i is None:
                bad.append((q['id'], g, 'NOT IN INDEX (repealed or missing)'))
                print(q['id'], g, '-> NOT IN INDEX')
                continue
            d = r.docs[i]
            print(f"{q['id']:4} {g:20} | {d['text'][:120].replace(chr(10), ' ')}")
    print('\nmissing gold ids:', bad)


def run(r, tau, verbose=False):
    rows = []
    for q in QS:
        hits = r.search(q['q'], k=5)
        ids = [h[0]['id'] for h in hits]
        a = r.answer(q['q'], tau=tau)
        rec = dict(id=q['id'], q=q['q'], gold=q['gold'], top5=ids,
                   cov=round(hits[0][2], 3) if hits else 0.0,
                   decision=a['decision'], reason=a['reason'])
        if q['gold']:
            rec['hit1'] = bool(ids) and ids[0] in q['gold']
            rec['hit3'] = bool(set(ids[:3]) & set(q['gold']))
            rec['hit5'] = bool(set(ids[:5]) & set(q['gold']))
            rec['rr'] = next((1 / (i + 1) for i, x in enumerate(ids) if x in q['gold']), 0.0)
            rec['correct_answer'] = rec['decision'] == 'answer' and rec['hit1']
            rec['false_refusal'] = rec['decision'] == 'refuse'
        else:
            rec['refused'] = rec['decision'] == 'refuse'
        rows.append(rec)
    return rows


def summarize(rows, tau):
    inl = [r for r in rows if r['gold']]
    oos = [r for r in rows if not r['gold']]
    n = len(inl)
    out = dict(
        tau=tau, n_in=len(inl), n_oos=len(oos),
        recall1=round(sum(r['hit1'] for r in inl) / n, 3),
        recall3=round(sum(r['hit3'] for r in inl) / n, 3),
        recall5=round(sum(r['hit5'] for r in inl) / n, 3),
        mrr=round(sum(r['rr'] for r in inl) / n, 3),
        answer_correct=round(sum(r['correct_answer'] for r in inl) / n, 3),
        false_refusal=round(sum(r['false_refusal'] for r in inl) / n, 3),
        refusal_on_oos=round(sum(r['refused'] for r in oos) / max(1, len(oos)), 3),
    )
    out['balanced'] = round(0.5 * out['answer_correct'] + 0.5 * out['refusal_on_oos'], 3)
    return out


if __name__ == '__main__':
    r = Retriever(load())
    if '--verify' in sys.argv:
        verify(r)
        raise SystemExit
    best = None
    for tau in [x / 100 for x in range(20, 96, 5)]:
        rows = run(r, tau)
        s = summarize(rows, tau)
        print(json.dumps(s, ensure_ascii=False))
        if best is None or s['balanced'] > best[0]['balanced']:
            best = (s, rows)
    print('\nBEST', json.dumps(best[0], ensure_ascii=False))
    json.dump(dict(summary=best[0], rows=best[1]),
              open(f'{ROOT}/eval/results.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n--- failures at best tau ---')
    for row in best[1]:
        if row['gold'] and not row['correct_answer']:
            print(f"{row['id']} cov={row['cov']} {row['decision']}/{row['reason']} gold={row['gold']} top5={row['top5'][:3]}")
    for row in best[1]:
        if not row['gold'] and not row['refused']:
            print(f"{row['id']} WRONGLY ANSWERED cov={row['cov']} top={row['top5'][0]}")
