"""Run with bpy 4.3 on Python 3.11. All 2.5D images and overlays share these cameras."""
import bpy
import math
import sys
import json
import os
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import scene as m
from model import OUT, W, D, cy, cy1, x0, y0

area = sys.argv[1]
exterior = area == 'community'
folder = Path(os.getenv('DEST',OUT))
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = 'CYCLES'
s.cycles.samples = int(os.getenv('SAMPLES', '6'))
s.cycles.use_denoising = True
s.cycles.max_bounces = 4
s.render.threads_mode = 'FIXED'
s.render.threads = 7
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'JPEG'
s.render.image_settings.quality = 93
s.view_settings.view_transform = 'AgX'
s.view_settings.look = 'AgX - Medium High Contrast'
s.world = bpy.data.worlds.new('Daylight')
s.world.use_nodes = True
sky = s.world.node_tree.nodes.get('Background')
sky.inputs[0].default_value = (.87,.94,1,1)
sky.inputs[1].default_value = .62
mats = {}


def mat(hexcode):
    if hexcode not in mats:
        a = bpy.data.materials.new(hexcode)
        a.diffuse_color = [((int(hexcode[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4)]+[1]
        a.use_nodes = True
        bs = a.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value = a.diffuse_color
        bs.inputs['Roughness'].default_value = .69
        if hexcode=='ffffff':
            bs.inputs['Emission Color'].default_value = (1,.99,.93,1)
            bs.inputs['Emission Strength'].default_value = 3.5
        mats[hexcode] = a
    return mats[hexcode]


def obj(data,name):
    a = bpy.data.objects.new(name,data)
    s.collection.objects.link(a)
    return a


if exterior:
    m.community()
else:
    m.interior()
m.group='Ground'
m.box('e5eeec',0,0,-(.65 if not exterior else 1.2),1000,1000,.05)
for name,(verts,faces,cols) in m.groups.items():
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    palette = list(dict.fromkeys(cols))
    for color in palette:
        mesh.materials.append(mat(color))
    mesh.polygons.foreach_set('material_index',[palette.index(c) for c in cols])
    mesh.update()
    a = obj(mesh,name)
    if not exterior and name.startswith(('Furniture','Slab','Obstructions','Door frames','Blackboard')):
        mod = a.modifiers.new('Edge softening','BEVEL')
        mod.width = .014
        mod.segments = 2
        mod.use_clamp_overlap = False
        mod.limit_method='ANGLE'

sun = obj(bpy.data.lights.new('Sun','SUN'),'Sun')
sun.data.energy = 3.8
sun.data.angle = .17
sun.data.color = (1,.935,.84)
sun.rotation_euler = Vector((.55,.46,-1)).to_track_quat('-Z','Y').to_euler()
lamps = []
if not exterior:
    for x in (1.6,5,8.4,11.8,15.2,18.6,22):
        lamp = obj(bpy.data.lights.new('Hall lighting','AREA'),'Hall lighting')
        lamp.location = (x,10.5,3.7)
        lamp.data.energy = 65
        lamp.data.size = 1.9
        lamps.append(lamp)


def camera(name,loc,aim,size,persp=False):
    c = obj(bpy.data.cameras.new(name),name)
    c.location = loc
    c.rotation_euler = (Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    c.data.clip_end = 1500
    if persp:
        c.data.angle = math.radians(size)
        c.data.sensor_fit = 'HORIZONTAL'
    else:
        c.data.type = 'ORTHO'
        c.data.ortho_scale = size
    return c


if exterior:
    cams = {'community':camera('Community',(-98,-146,199),(-9,43,1),218)}
else:
    cams = {
        'cut':camera('Classrooms',(-43,-12,62),(5.5,10.5,1.08),26.8),
        'plan':camera('Plan',(5.5,10.5,70),(5.5,10.5,0),24.8),
        'reverse':camera('East',(54,33,62),(5.5,10.5,1.08),26.8),
        **{k:camera(k,*v,True) for k,v in m.CAMERAS.items()}
    }
    cams['plan'].rotation_euler=(0,0,math.pi/2)


def show(key):
    s.camera = cams[key]
    is_eye = key in m.CAMERAS
    s.render.resolution_x = int(os.getenv('WIDTH','1580'))
    if is_eye:
        s.render.resolution_x = min(s.render.resolution_x, 1280)
    s.render.resolution_y = round(s.render.resolution_x*(9/16 if is_eye else .76))
    if not exterior:
        for asset,hide in [('Full height',not is_eye),('Mounts',is_eye)]:
            s.objects[asset].hide_render = hide
            s.objects[asset].hide_viewport = hide
        for a in lamps:
            a.hide_render = a.hide_viewport = not is_eye
    bpy.context.view_layer.update()


def project(c,q):
    p=world_to_camera_view(s,c,Vector(q))
    return [round(p.x,7),round(1-p.y,7)]


def grid():
    # Samples at 1.2 m, point-in-frustum plus nearest mesh hit, excluding locker footprint.
    visible = [0]*(110*30)
    for bit,key in enumerate(m.CAMERAS):
        show(key)
        c=s.camera
        deps=bpy.context.evaluated_depsgraph_get()
        for i in range(110*30):
            x,y=(i%110+.5)*.1,cy+(i//110+.5)*.1
            l,b,r,t=m.LOCKER
            if not cy+.1 < y < cy1-.1 or (l-.001<=x<=r+.001 and b<=y<=t):
                visible[i]=4
                continue
            q=Vector((x,y,1.2))
            p=world_to_camera_view(s,c,q)
            if p.z<=0 or not 0<=p.x<=1 or not 0<=p.y<=1:
                continue
            ray=q-c.location
            if not s.ray_cast(deps,c.location,ray.normalized(),distance=ray.length-.0001)[0]:
                visible[i] |= 1<<bit
    return ''.join(map(str,visible))


meta = {}
if not exterior:
    meta = dict(mask=grid(),cameras=m.CAMERAS,doors=m.DOORS,locker=m.LOCKER)
for k,c in cams.items():
    if k in m.CAMERAS:
        continue
    show(k)
    meta[k]=[project(c,p) for p in ((0,0,0),(1,0,0),(0,1,0),(0,0,1))]
(folder/(area+'.json')).write_text(json.dumps(meta))
show(next(iter(cams)))
if not os.getenv('SKIP_SAVE'):
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/(area+'.blend')),compress=True)
for k in sys.argv[2:] or cams:
    show(k)
    s.render.filepath=str(folder/(k+'.jpg'))
    bpy.ops.render.render(write_still=True)
