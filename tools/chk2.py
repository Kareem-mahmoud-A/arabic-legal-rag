from _root import ROOT
import json
arts=[a for a in json.load(open(f'{ROOT}/corpus/articles.json',encoding='utf-8')) if a['law_slug']=='civil-1948']
nums=[a['article'] for a in arts]
seen=set(nums); gaps=[x for x in range(1,max(nums)+1) if x not in seen]
print('gaps',gaps)
for i in range(1,len(arts)):
    if arts[i]['article']-arts[i-1]['article']>1:
        print('jump at index',i,arts[i-1]['id'],'->',arts[i]['id'],'label',arts[i]['article_label'])
        print('   prev tail:',arts[i-1]['text'][-90:].replace(chr(10),' '))
        print('   next head:',arts[i]['text'][:90].replace(chr(10),' '))
print('--- sample ---')
for a in arts[48:66]: print('  ',a['id'],a['article_label'],'|',a['text'][:60].replace(chr(10),' '))
