import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import re, html, json, sys

DIGMAP = {ord(c): str(i) for i, c in enumerate('٠١٢٣٤٥٦٧٨٩')}
DIGMAP.update({ord(c): str(i) for i, c in enumerate('۰۱۲۳۴۵۶۷۸۹')})

def totext(path):
    s = open(path, encoding='utf-8', errors='replace').read()
    s = re.sub(r'<script.*?</script>|<style.*?</style>', '', s, flags=re.S)
    s = re.sub(r'<br\s*/?>|</p>|</div>|</h[1-6]>|</li>', '\n', s)
    t = html.unescape(re.sub(r'<[^>]+>', ' ', s))
    t = t.translate(DIGMAP)
    t = re.sub(r'[ \t\u00a0]+', ' ', t)
    t = re.sub(r'\n[ \t]*\n+', '\n', t)
    return t.strip()

def segments(t):
    """Split text on article markers at line start: مادة (X) or مادة X"""
    pat = re.compile(r'(?m)^\s*(?:ال)?مادة\s*\(\s*([^)\n]{1,25}?)\s*\)\s*$')
    ms = list(pat.finditer(t))
    out = []
    for i, m in enumerate(ms):
        end = ms[i+1].start() if i+1 < len(ms) else len(t)
        out.append((m.group(1), t[m.end():end].strip()))
    return out, len(ms)

if __name__ == '__main__':
    for f in sys.argv[1:]:
        t = totext(f)
        segs, n = segments(t)
        print('==', f, 'chars', len(t), 'segments', n)
        for lab, body in segs[:4]:
            print('   [', lab, ']', body[:90].replace('\n', ' '))
        print('   ...')
        for lab, body in segs[-3:]:
            print('   [', lab, ']', body[:90].replace('\n', ' '))
