"""Cross-check the solution against Blender's camera math, not just scoring code."""
from pathlib import Path
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import bpy,json,math
D=Path(__file__).resolve().parent
data=json.loads((D/'verified.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(D/'选址验证.blend'))
sc=bpy.context.scene
graph=bpy.context.evaluated_depsgraph_get()
count=hits=0
for i,z in enumerate(data['zones'],1):
 x,y,X,Y=z['rect'];nx,ny=z['grid'];step=data['step']
 for label,c in z['choices'].items():
  cam=sc.objects[{'A':'P','B':'T'}.get(label,label)+str(i)]
  assert math.isclose(math.degrees(cam.data.angle),c['cam'][2],abs_tol=.0001)
  assert abs((cam.matrix_world.translation-Vector(c['cam'][0])).length)<.001
  assert len(c['map'])==nx*ny==sum(c['counts'])
  for j,state in enumerate(c['map']):
   p=Vector((x+step*(j%nx+.5),Y-step*(j//nx+.5),data['sampleZ']))
   u,v,d=world_to_camera_view(sc,cam,p)
   assert (0<=u<=1 and 0<=v<=1 and d>0)==(state!='1'),(i,label,j,state,u,v,d)
   count+=1
   if state!='1' and j%23==0:
    diff=p-cam.location
    hit,*_=sc.ray_cast(graph,cam.location,diff.normalized(),distance=diff.length-.001)
    assert hit==(state in '23'),(i,label,j,state,hit)
    hits+=1
 a,b=z['choices']['first'],z['choices']['add']
 assert a['mount']!=b['mount']
 assert z['union']==sum(u=='0' or v=='0' for u,v in zip(a['map'],b['map']))
 assert z['dup']==sum(u=='0' and v=='0' for u,v in zip(a['map'],b['map']))
 assert z['union']>=z['choices']['main']['counts'][0]
print('Projection checks',count,'direct scene ray checks',hits)
