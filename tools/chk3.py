from _root import ROOT
import json
arts={a['id']:a for a in json.load(open(f'{ROOT}/corpus/articles.json',encoding='utf-8'))}
for k in ['civil-1948:147','civil-1948:557','civil-1948:558','civil-1948:559','civil-1948:89','civil-1948:1']:
    a=arts.get(k)
    print(k,'->',(a['text'][:180].replace(chr(10),' ') if a else 'MISSING'))
    print()
