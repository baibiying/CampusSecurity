"""Learn which camera settings are worth testing, then verify every selected setting."""
from pathlib import Path
import json, csv, hashlib, math
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
D=Path(__file__).resolve().parent
def read(name):return json.loads((D/name).read_text())
cfg=read('zones.json');rays=read('rays.json')
assert rays['model']==hashlib.sha256((D.parent/'模型/永联校区概念.blend').read_bytes()).hexdigest()
assert cfg['step']==rays['step'] and cfg['sampleZ']==rays['sampleZ']
def direction(pos,t):
 x,y,z=np.subtract(t,pos)
 return math.degrees(math.atan2(y,x)),math.degrees(math.atan2(-z,math.hypot(x,y)))
def setup(z,g):
 x,y,X,Y=z['rect']; nx,ny=g['grid'];h=cfg['step']
 assert g['rect']==z['rect'] and g['mounts'][2:]==z['extra']
 gx,gy=np.meshgrid(x+h*(np.arange(nx)+.5),Y-h*(np.arange(ny)+.5))
 xyz=np.array([gx.ravel(),gy.ravel(),np.full(nx*ny,cfg['sampleZ'])])
 delta=[xyz-np.array(pos)[:,None] for pos in g['mounts']]
 hit=[np.frombuffer(s.encode(),dtype=np.uint8)-48 for s in g['hits']]
 lengths=[np.linalg.norm(d,axis=0) for d in delta]
 def measure(p,stable=True):
  m,az,pit,fov=p;u,v,w=delta[m]
  a=math.radians(az);b=math.radians(pit);tan=math.tan(math.radians(fov*.5))
  run=math.cos(a)*u+math.sin(a)*v;side=math.sin(a)*u-math.cos(a)*v
  depth=run*math.cos(b)-w*math.sin(b);up=run*math.sin(b)+w*math.cos(b)
  inside=(depth>0)&(abs(side)<=depth*tan)&(abs(up)<=depth*tan*9/16)
  if stable:
   # All nine yaw/pitch error pairs must keep this same sample in frame.
   safe=inside.copy()
   for da in [-2,0,2]:
    aa=math.radians(az+da)
    forward=math.cos(aa)*u+math.sin(aa)*v
    lat=abs(math.sin(aa)*u-math.cos(aa)*v)
    for dp in [-2,0,2]:
     if da==dp==0:continue
     bb=math.radians(pit+dp)
     d=forward*math.cos(bb)-w*math.sin(bb)
     safe &= (lat<=d*tan)&(abs(forward*math.sin(bb)+w*math.cos(bb))<=d*tan*9/16)
  ppm=cfg['pixels']/(2*tan*np.maximum(lengths[m],1e-8))
  # Status codes: 0 usable, 1 out of frame, 2 foliage, 3 other occlusion, 4 low pixel density
  state=np.where(~inside,1,np.where(hit[m]!=0,hit[m]+1,np.where(ppm<cfg['minPPM'],4,0))).astype(np.uint8)
  if stable:state[(state==0)&(~safe)]=5
  return state
 pool=[];features=[]
 for m,pos in enumerate(g['mounts']):
  angles={round(direction(pos,(i,j,cfg['sampleZ']))[0],2) for i in np.linspace(x+.75,X-.75,5) for j in np.linspace(y+.75,Y-.75,5)}
  for yaw in sorted(angles):
   for pit in [5,10,15,22,30]:
    for fov in [42,56,70,84,98]:
     pool.append((m,yaw,pit,fov))
     features.append([m,*pos,math.sin(math.radians(yaw)),math.cos(math.radians(yaw)),pit,fov])
 for i,(pos,target,fov) in enumerate(g['base']):
  pool.append((i,*direction(pos,target),fov))
 return measure,pool,np.array(features,dtype=float)
def solve(z,g,index):
 measure,pool,F=setup(z,g);n=len(F);cache={}
 def code(i):
  if i not in cache:cache[i]=measure(pool[i])
  return cache[i]
 rows=[]
 def learn(target,seed,exclude=-1):
  valid=np.flatnonzero(F[:,0]!=exclude)
  rng=np.random.default_rng(seed)
  train=rng.choice(valid,size=400,replace=False)
  score=lambda i:int(np.sum((code(i)==0)&target))
  labels=np.array([score(i) for i in train])
  model=ExtraTreesRegressor(n_estimators=72,min_samples_leaf=2,random_state=seed,n_jobs=1).fit(F[train],labels)
  test=np.setdiff1d(valid,train);pred=model.predict(F[test])
  # Include per-position predictions to avoid missing a less frequent mount.
  shortlist=set(train.tolist())
  for m in range(len(g['mounts'])):
   r=np.flatnonzero(F[test,0]==m)
   shortlist.update(test[r[np.argsort(-pred[r],kind='stable')[:40]]].tolist())
  shortlist.update(i for i in [n,n+1] if pool[i][0]!=exclude)
  def choose(indices):
   # For equal scores prefer A, then B, then minimal optical change.
   return max(indices,key=lambda i:(score(i),int(i>=n),-pool[i][0],-abs(pool[i][3]-70),-i))
  best=choose(shortlist)
  # Independent exhaustive control, sharing no labels with the learner.
  exact=choose([*valid,*[i for i in [n,n+1] if pool[i][0]!=exclude]])
  rows.append(dict(total=len(valid),train=len(train),verified=len(shortlist),proposed=score(best),exhaustive=score(exact),fallback=score(exact)>score(best)))
  return (exact if score(exact)>score(best) else best),shortlist
 one,candidates=learn(np.ones_like(code(n),bool),183+index)
 two,_=learn(code(one)!=0,447+index,pool[one][0])
 adjust=max([i for i,p in enumerate(pool) if p[0]==0],key=lambda i:int(np.sum(code(i)==0)))
 # Start with the learned residual solution. Exhaustively bound the union of all distinct-mount pairs.
 masks=[int.from_bytes(np.packbits(code(i)==0).tobytes(),'little') for i in range(len(pool))]
 sizes=[m.bit_count() for m in masks]
 rank=sorted(range(len(pool)),key=lambda i:(-sizes[i],pool[i][0],i))
 first=one;best=(masks[one]|masks[two]).bit_count()
 before=best
 for j,a in enumerate(rank):
  if sizes[a]*2<=best:break
  for b in rank[j+1:]:
   if sizes[a]+sizes[b]<=best:break
   if pool[a][0]==pool[b][0]:continue
   score=(masks[a]|masks[b]).bit_count()
   if score>best:first,two,best=a,b,score
 rows.append(dict(greedy=before,exact=best))
 def descr(i):
  m,az,pit,fov=pool[i];a,b=map(math.radians,[az,pit]);pos=g['mounts'][m]
  aim=[pos[0]+math.cos(a)*16,pos[1]+math.sin(a)*16,pos[2]-math.tan(b)*16]
  st=code(i)
  return dict(mount=m,cam=[pos,aim,fov],pitch=round(pit,2),yaw=round(az,2),counts=np.bincount(st,minlength=6).tolist(),map=(st+48).tobytes().decode())
 choices={k:descr(i) for k,i in zip(['A','B','tune','main','first','add'],[n,n+1,adjust,one,first,two])}
 union=int(((code(first)==0)|(code(two)==0)).sum());dup=int(((code(first)==0)&(code(two)==0)).sum())
 assert rows[0]['exhaustive']==choices['main']['counts'][0]>=max(choices[i]['counts'][0] for i in ['A','B','tune'])
 assert union==best==choices['first']['counts'][0]+choices['add']['counts'][0]-dup
 out=dict(name=z['name'],task=z['task'],check=z['check'],rect=z['rect'],grid=g['grid'],choices=choices,union=union,dup=dup,n=len(code(n)),audit=rows)
 print(z['name'],len(code(n)),[(k,v['mount'],v['counts'],v['cam'][2],v['pitch'],v['yaw']) for k,v in choices.items()],union,dup,rows,flush=True)
 return out
if __name__=='__main__':
 zones=[solve(z,g,i) for i,(z,g) in enumerate(zip(cfg['zones'],rays['zones']))]
 out={**cfg,'zones':zones,'model':rays['model']}
 (D/'result.json').write_text(json.dumps(out,ensure_ascii=False,indent=1))
 with (D/'分区核算.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow('模拟区域 方案 模拟位置 高度m 水平视角度 下倾角度 采样点 达标 画幅外 绿化遮挡 其他遮挡 像素密度不足 角度敏感 达标比例 双机重复点'.split())
  for z in zones:
   for k,label in zip(['A','B','tune','main','first','add'],['原A','原B','A原位调整','单机最优','双机镜头1','双机镜头2']):
    c=z['choices'][k];w.writerow([z['name'],label,c['mount']+1,c['cam'][0][2],c['cam'][2],c['pitch'],z['n'],*c['counts'],f"{c['counts'][0]/z['n']:.2%}",''])
   w.writerow([z['name'],'双机去重','','','','',z['n'],z['union'],'','','','','',f"{z['union']/z['n']:.2%}",z['dup']])
