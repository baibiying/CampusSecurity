"""Reevaluate bound solutions using independent angular mounting perturbations."""
from search import D,read,rays,setup,hashlib
from itertools import product
import json, csv
s=read('result.json')
seq=list(product([0,-2,2],repeat=2))
for i,z in enumerate(s['zones']):
 g=rays['zones'][i];measure,_,_=setup({**z,'extra':g['mounts'][2:]},g);sets={}
 for k,c in z['choices'].items():
  samples=[]
  for da,dp in seq:
   from search import direction
   a,b,fov=c['cam'];yaw,pitch=direction(a,b)
   status=measure((c['mount'],yaw+da,pitch+dp,fov),stable=False)
   if (da,dp)==(0,0):
    assert (status+48).tobytes().decode()==c['map'].replace('5','0')
   samples.append(status==0)
  assert int(__import__('numpy').logical_and.reduce(samples).sum())==c['counts'][0]
  c['nominal']=int(samples[0].sum())
  sets[k]=samples
  c['worst']=min(int(m.sum()) for m in samples)
 z['nominal']=int((sets['first'][0]|sets['add'][0]).sum())
 z['worst']=min(int((a|b).sum()) for a,b in product(sets['first'],sets['add']))
 print(z['name'],[(k,round(c['worst']*100/z['n'],1)) for k,c in z['choices'].items()],round(z['worst']*100/z['n'],1))
(D/'verified.json').write_text(json.dumps(s,ensure_ascii=False,indent=1))
with (D/'角度偏差测试.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['模拟区域','方案','总点数','标称达标点','测试内最低达标点','标称比例','测试内最低比例','组合数'])
 for z in s['zones']:
  for k,label in zip(['A','B','tune','main','pair'],['原A','原B','A原位调整','单机最优','双机去重']):
   a,b=(z['nominal'],z['worst']) if k=='pair' else (z['choices'][k]['nominal'],z['choices'][k]['worst'])
   w.writerow([z['name'],label,z['n'],a,b,f"{a/z['n']:.2%}",f"{b/z['n']:.2%}",81 if k=='pair' else 9])
