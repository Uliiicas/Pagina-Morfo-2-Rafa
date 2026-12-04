from psd_tools import PSDImage
import json
p=PSDImage.open('/tmp/w/panel.psd')
L=[]
for g in p:
  if g.name=='texto lugares':
    for l in g:
      if l.kind=='type':
        x0,y0,x1,y1=l.bbox
        L.append(dict(name=l.text.replace('\r',' ').replace('\x03',' ').strip(), x=(x0+x1)/2, y=(y0+y1)/2-190, bbox=[x0,y0-190,x1,y1-190]))
json.dump(L,open('/tmp/w/labels.json','w'),ensure_ascii=False,indent=0)
for l in L: print(l['name'][:35], round(l['x']), round(l['y']))
