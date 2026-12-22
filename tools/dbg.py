from _root import ROOT
import sys
sys.path.insert(0,f'{ROOT}/tools')
import build_corpus as bc
import re
t = bc.totext(f'{ROOT}/raw/has_14-2025.html')
ms = list(bc.MARK.finditer(t))
for i,m in enumerate(ms[:20]):
    print(i, repr(m.group(1)), bc.art_no(m.group(1)))
print('--- civil first 6')
t2 = bc.totext(f'{ROOT}/raw/has_civil.html')
for i,m in enumerate(list(bc.MARK.finditer(t2))[:6]):
    print(i, repr(m.group(1)), bc.art_no(m.group(1)))
