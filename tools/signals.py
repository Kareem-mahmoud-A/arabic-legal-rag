from _root import ROOT
import json, statistics
from retriever import Retriever, load
QS = json.load(open(f'{ROOT}/eval/questions.json', encoding='utf-8'))
r = Retriever(load())
print(f"{'id':4} {'gold':22} {'s1':>6} {'s2':>6} {'mean':>6} {'z':>5} {'cov':>5} {'rare':>5} top1")
for q in QS:
    hits = r.search(q['q'], k=10)
    if not hits:
        print(q['id'], 'no hits'); continue
    s = [h[1] for h in hits]
    s1, s2 = s[0], (s[1] if len(s) > 1 else 0)
    mean = statistics.mean(s[1:]) if len(s) > 1 else 0
    sd = statistics.pstdev(s[1:]) if len(s) > 2 else 1e-9
    z = (s1 - mean) / (sd + 1e-9)
    cov, rare = hits[0][2], hits[0][3]
    g = (q['gold'] or ['-'])[0]
    print(f"{q['id']:4} {g:22} {s1:6.2f} {s2:6.2f} {mean:6.2f} {z:5.2f} {cov:5.2f} {str(rare):>5} {hits[0][0]['id']}")
