"""Precompute true model visibility for the candidate mounts. Run under bpy."""
from pathlib import Path
import json, hashlib
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
D=Path(__file__).resolve().parent
src=D.parent/'模型'
config=json.loads((D/'zones.json').read_text())
layout=json.loads((src/'layout.json').read_text())
model=src/'永联校区概念.blend'
bpy.ops.wm.open_mainfile(filepath=str(model))
scene=bpy.context.scene
meshes=[]; verts=[]; faces=[]; ids=[]
for obj in scene.objects:
 if obj.type!='MESH' or obj.name=='studio':continue
 n=len(verts)
 verts.extend([obj.matrix_world@v.co for v in obj.data.vertices])
 faces.extend([tuple(n+i for i in p.vertices) for p in obj.data.polygons])
 green=set('639b66 609f6b 71a653 8fba57 509576 78b760 a3bb55 428565 5c9a5a 76a975 836e56 629d59 8ab958 88bc67 95be57'.split())
 ids.extend(['07 trees' if obj.data.materials[p.material_index].name in green else obj.name for p in obj.data.polygons]);meshes.append(obj.name)
tree=BVHTree.FromPolygons(verts,faces)
def trace(pos,pt):
 v=Vector(pt)-Vector(pos)
 hit,normal,idx,d=tree.ray_cast(Vector(pos),v.normalized(),max(0,v.length-.001))
 if hit is None:return 0
 return 1 if ids[idx]=='07 trees' else 2
out=dict(model=hashlib.sha256(model.read_bytes()).hexdigest(),geometry=sorted(meshes),zones=[])
for i,z in enumerate(config['zones'],1):
 base=[layout['cameras'][k+str(i)] for k in 'PT']
 for cam,key in zip(base,'PT'):
  actual=scene.objects[key+str(i)]
  assert (Vector(cam[0])-actual.location).length<.001
 mounts=[c[0] for c in base]+z['extra']
 x,y,X,Y=z['rect'];h=config['step'];nx=round((X-x)/h);ny=round((Y-y)/h)
 pts=[(x+(a+.5)*h,Y-(b+.5)*h,config['sampleZ']) for b in range(ny) for a in range(nx)]
 values=[''.join(str(trace(cam,p)) for p in pts) for cam in mounts]
 out['zones'].append(dict(base=base,mounts=mounts,grid=[nx,ny],hits=values,rect=z['rect']))
 print(z['name'],nx*ny,[(m.count('0'),m.count('1'),m.count('2')) for m in values])
out['step']=config['step'];out['sampleZ']=config['sampleZ']
(D/'rays.json').write_text(json.dumps(out,ensure_ascii=False))
