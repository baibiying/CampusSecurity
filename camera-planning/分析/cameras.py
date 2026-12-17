"""Render every proposed setting against the same Blender scene. No remote services."""
from pathlib import Path
import json,math,sys
import bpy
from mathutils import Vector
D=Path(__file__).resolve().parent
out=D/'镜头';out.mkdir(exist_ok=True)
res=json.loads((D/'result.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(D.parent/'模型/永联校区概念.blend'))
s=bpy.context.scene
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.cycles.samples=4
s.render.threads_mode='FIXED';s.render.threads=6
s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=96
old=s.camera;camlist=[]
for i,z in enumerate(res['zones'],1):
 for k in ('first','add','main','tune'):
  info=z['choices'][k];a,b,f=info['cam'];id=f'{k}{i}'
  data=bpy.data.cameras.new(id);data.type='PERSP';data.sensor_fit='HORIZONTAL';data.angle=math.radians(f)
  cam=bpy.data.objects.new(id,data);s.collection.objects.link(cam)
  cam.location=a;cam.rotation_euler=(Vector(b)-Vector(a)).to_track_quat('-Z','Y').to_euler()
  camlist.append(cam)
s.camera=camlist[0];s.render.filepath='//preview.jpg'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(D/'选址验证.blend'),compress=True)
for cam in camlist:
 if len(sys.argv)>1 and cam.name not in sys.argv[1:]:continue
 s.camera=cam;s.render.filepath=str(out/(cam.name+'.jpg'));bpy.ops.render.render(write_still=True)
