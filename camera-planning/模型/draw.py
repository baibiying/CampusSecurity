import bpy,sys,os,math,json
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import campus as M
where=Path(__file__).resolve().parent.parent
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES';s.cycles.samples=int(os.getenv("SAMPLES","6"));s.cycles.use_denoising=True;s.cycles.max_bounces=3
s.render.resolution_percentage=100;s.render.film_transparent=False
s.render.image_settings.file_format='PNG'
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.world=bpy.data.worlds.new('Light');s.world.use_nodes=True
s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.82,.91,1.,1)
s.world.node_tree.nodes.get('Background').inputs[1].default_value=.46
def color(c):
 v=[int(c[j:j+2],16)/255 for j in [0,2,4]];return [((x+.055)/1.055)**2.4 for x in v]+[1]
mats={}
def mat(c):
 if c in mats:return mats[c]
 m=bpy.data.materials.new(c);m.diffuse_color=color(c)
 m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF')
 bs.inputs['Base Color'].default_value=color(c)
 bs.inputs['Roughness'].default_value=.79
 bs.inputs['Specular IOR Level'].default_value=.21
 mats[c]=m;return m
def obj(data,name):
 a=bpy.data.objects.new(name,data);s.collection.objects.link(a);return a
M.group='studio'
M.box('eaf1f1',-1500,-1500,-4.37,3000,3000,0)
for g,(verts,faces,colors) in M.meshes.items():
 d=bpy.data.meshes.new(g);d.from_pydata(verts,[],faces)
 palette=list(dict.fromkeys(colors));idx={c:i for i,c in enumerate(palette)}
 for c in palette:d.materials.append(mat(c))
 d.polygons.foreach_set('material_index',[idx[c] for c in colors]);d.update()
 obj(d,g)
sun=obj(bpy.data.lights.new('Sun','SUN'),'Sun');sun.data.energy=4.65;sun.data.angle=.105;sun.data.color=(1,.934,.83)
sun.rotation_euler=Vector((-.15,.82,-1)).to_track_quat('-Z','Y').to_euler()
def makecam(name,loc,target,sz,mode='ORTHO'):
 c=obj(bpy.data.cameras.new(name),name);c.data.type=mode;c.data.clip_end=2000;c.location=loc;c.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
 if mode=='ORTHO':c.data.ortho_scale=sz
 else:c.data.angle=math.radians(sz)
 return c
cams={'a':makecam('East',(427,-108,400),(66,75,4),446),'b':makecam('West',(-325,226,390),(66,63,4),461),'c':makecam('Plan',(67,65,680),(67,65,0),520)}
for k,(pos,end,fov) in M.demo.items():cams[k]=makecam(k,pos,end,fov,'PERSP')
s.camera=cams['a']
s.render.threads_mode="FIXED";s.render.threads=7
W=int(os.getenv('W','1100'));s.render.resolution_x=W;s.render.resolution_y=round(W*.737)
bpy.context.view_layer.update()
def proj(c,x,y,z):
 p=world_to_camera_view(s,c,Vector((x,y,z)))
 return [round(p.x,7),round(1-p.y,7)]
layout={k:[proj(c,*q) for q in [(0,0,0),(100,0,0),(0,100,0),(0,0,100)]] for k,c in cams.items() if k in 'abc'}
(where/'模型/layout.json').write_text(json.dumps(dict(proj=layout,obstacles=M.walls,cameras=M.demo)))
if os.getenv('SAVE'):
 bpy.ops.wm.save_as_mainfile(filepath=str(where/'模型/永联校区概念.blend'),compress=True)
for k in sys.argv[1:]:
 s.camera=cams[k]
 if len(k)>1:
  s.render.resolution_x=960;s.render.resolution_y=540
 else:
  s.render.resolution_x=W;s.render.resolution_y=round(W*.737)
 s.render.filepath=str(Path(os.getenv("DEST",where))/(k+'.png'))
 bpy.ops.render.render(write_still=True)
