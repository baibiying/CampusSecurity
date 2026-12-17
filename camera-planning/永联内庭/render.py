"""Generate the stills, native scene and web model from one coordinate system."""
import os, json, sys
from math import radians, pi, atan, tan
from pathlib import Path
import bpy
from mathutils import Vector
import architecture as a

OUT=Path(os.getenv('OUT',Path(__file__).resolve().parents[2]/'public'/'yonglian'))
OUT.mkdir(exist_ok=True,parents=True)
width=int(os.environ.get('WIDTH',1600))
samples=int(os.environ.get('SAMPLES',16))
views={
    'hall': ((25.18,9.68,1.54),(13,9.93,1.52),77,0),
    'class': ((17.47,7.17,1.68),(10.68,3.71,1.45),85,0),
    'yard': ((4.67,26.44,5.88),(20.1,15,2.19),82,0),
    'pergola': ((34.68,21.05,-2.46),(22,21.56,-2.60),81,0),
    'section': ((32,27,21),(18,5.55,1.08),0,29),
    'aerial': ((161,-34,125),(22.5,36,2),0,166),
}
section={'Section base','Partition','Furniture 9','Furniture 18','Room 9','Room 18'}
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.render.threads_mode='FIXED'
s.render.threads=int(os.getenv('THREADS','5'))
s.render.resolution_x=width
s.render.resolution_y=round(width*.625)
s.render.resolution_percentage=100
s.render.image_settings.file_format='JPEG'
s.render.image_settings.quality=94
s.cycles.samples=samples
s.cycles.max_bounces=3
s.cycles.transparent_max_bounces=7
s.cycles.diffuse_bounces=2
s.cycles.use_denoising=True
s.cycles.use_adaptive_sampling=False
s.cycles.sample_clamp_indirect=3
s.cycles.use_light_tree=True
s.render.use_persistent_data=True
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=.45
s.world=bpy.data.worlds.new('Sky')
s.world.use_nodes=True
bg=s.world.node_tree.nodes.get('Background')
bg.inputs['Color'].default_value=(.68,.826,1,1)
bg.inputs['Strength'].default_value=.79

def obj(name,data,xyz=(0,0,0)):
    ob=bpy.data.objects.new(name,data)
    s.collection.objects.link(ob)
    ob.location=xyz
    return ob

def aim(ob,v):
    ob.rotation_euler=Vector(v).to_track_quat('-Z','Y').to_euler()

def rgb(hex):
    return tuple((int(hex[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1.,)

palette=dict(plaster='f5f3eb',oak='daad79',teak='996540',glazing='bed7dd',terrazzo='dddcd1',light='fff5d9')
materials={}
def mat(key):
    if key in materials:return materials[key]
    m=bpy.data.materials.new(key)
    materials[key]=m
    m.use_nodes=True
    nt=m.node_tree
    new=nt.nodes.new
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    col=rgb(palette.get(key,key))
    m.diffuse_color=col
    bs.inputs['Base Color'].default_value=col
    bs.inputs['Roughness'].default_value=.55
    if key in (a.iron,a.steel,a.cap,a.metal,a.brass):
        bs.inputs['Metallic'].default_value=.55
        bs.inputs['Roughness'].default_value=.28
    if key=='glazing':
        bs.inputs['Roughness'].default_value=.08
        tr=new('ShaderNodeBsdfTransparent')
        tr.inputs[0].default_value=(.92,.965,.989,1)
        mix=new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.075
        link(tr.outputs[0],mix.inputs[1])
        link(bs.outputs[0],mix.inputs[2])
        link(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    if key=='light':
        bs.inputs['Emission Color'].default_value=(1,.893,.734,1)
        bs.inputs['Emission Strength'].default_value=4
    if key in ('terrazzo','oak','teak','plaster'):
        wood=key in ('oak','teak')
        bs.inputs['Roughness'].default_value=.29 if key=='terrazzo' else .38 if wood else .75
        tc=new('ShaderNodeTexCoord')
        vec=new('ShaderNodeVectorMath')
        vec.operation='MULTIPLY'
        vec.inputs[1].default_value=(.5,9,1.5) if wood else (1,1,1)
        link(tc.outputs['Object'],vec.inputs[0])
        noise=new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=6.9 if wood else 92
        noise.inputs['Detail'].default_value=3
        link(vec.outputs[0],noise.inputs[0])
        ramp=new('ShaderNodeValToRGB')
        degree=.405 if wood else .23 if key=='terrazzo' else .035
        for i,e in enumerate(ramp.color_ramp.elements):
            e.position=.34+.32*i
            e.color=tuple(min(1,x*(1+degree*(1.65*i-1))) for x in col[:3])+(1.,)
        if key=='terrazzo':
            e=ramp.color_ramp.elements.new(.298)
            e.color=rgb('787260')
        link(noise.outputs['Fac'],ramp.inputs[0])
        link(ramp.outputs[0],bs.inputs['Base Color'])
        bump=new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.18
        bump.inputs['Distance'].default_value=.0012
        link(noise.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs[0],bs.inputs['Normal'])
    return m

groups={}
for group,(verts,faces,colors) in a.batches.items():
    geo=bpy.data.meshes.new(group)
    geo.from_pydata(verts,[],faces)
    keys={c:i for i,c in enumerate(dict.fromkeys(colors))}
    for c in keys:geo.materials.append(mat(c))
    geo.polygons.foreach_set('material_index',[keys[c] for c in colors])
    geo.update()
    ob=obj(group,geo)
    groups[ob.name]=group
    if group.startswith('Furniture') or group in ['Partition','Gallery','Room 9','Room 18']:
        bevel=ob.modifiers.new('Rounded edges','BEVEL')
        bevel.width=.006
        bevel.segments=2
        bevel.use_clamp_overlap=False
        bevel.harden_normals=True

font_path=os.environ.get('CJK_FONT','/System/Library/Fonts/STHeiti Medium.ttc')
font=bpy.data.fonts.load(font_path) if Path(font_path).is_file() else None
for group,text,xyz,size,color,side in a.labels:
    geo=bpy.data.curves.new(text,'FONT')
    geo.body=text
    geo.align_x='CENTER'
    geo.align_y='CENTER'
    if font and not text.isdigit():geo.font=font
    geo.size=size
    geo.extrude=.002
    geo.resolution_u=4
    geo.materials.append(mat(color))
    ob=obj(group+'-sign',geo,xyz)
    ob.rotation_euler=(pi/2,0,dict(east=pi/2,west=-pi/2,north=pi,south=0)[side])
    groups[ob.name]=group
    ob.select_set(True)
    bpy.context.view_layer.objects.active=ob
bpy.ops.object.convert(target='MESH')
bpy.ops.object.select_all(action='DESELECT')
sun=obj('Sun',bpy.data.lights.new('Sun','SUN'),(18,15,22))
sun.data.energy=5.7
sun.data.angle=.065
aim(sun,(-.65,-1,-1.16))
for xyz,energy,L in a.lights:
    lamp=obj('Luminaire',bpy.data.lights.new('Panel','AREA'),xyz)
    lamp.data.shape='RECTANGLE'
    lamp.data.size=L
    lamp.data.size_y=.25
    lamp.data.energy=energy
    lamp.data.color=(1,.916,.783)
for x in (13.5,22.5):
    lamp=obj('Window fill',bpy.data.lights.new('Fill','AREA'),(x,-.5,2.4))
    lamp.data.energy=235
    lamp.data.size=7
    lamp.data.shape='RECTANGLE'
    lamp.data.size_y=2
    lamp.data.color=(.83,.914,1.)
    aim(lamp,(0,1,-.35))
for key,(eye,target,fov,ortho) in views.items():
    c=obj(key,bpy.data.cameras.new(key),eye)
    aim(c,Vector(target)-Vector(eye))
    if ortho:
        c.data.type='ORTHO'
        c.data.ortho_scale=ortho
    else:c.data.angle=radians(fov)
    c.data.clip_end=500
s.camera=s.objects['hall']
s.objects['Section base'].hide_render=True
if 'export' in sys.argv:
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'yonglian.blend'),compress=True)
    bpy.ops.preferences.addon_enable(module='io_scene_gltf2')
    for ob in s.objects:ob.select_set(ob.type=='MESH')
    for key,m in materials.items():
        nt=m.node_tree
        nt.nodes.clear()
        bs=nt.nodes.new('ShaderNodeBsdfPrincipled')
        nt.links.new(bs.outputs[0],nt.nodes.new('ShaderNodeOutputMaterial').inputs[0])
        bs.inputs['Base Color'].default_value=m.diffuse_color
        if key=='glazing':
            bs.inputs['Alpha'].default_value=.19
            m.surface_render_method='BLENDED'
    bpy.ops.export_scene.gltf(filepath=str(OUT/'yonglian.glb'),export_format='GLB',
                              use_selection=True,export_apply=False,export_yup=True)
    (OUT/'views.json').write_text(json.dumps(dict(views=views,section=sorted(section)),indent=2))
else:
    for key in sys.argv[1:] or views:
        for name,group in groups.items():
            s.objects[name].hide_render=(group not in section) if key=='section' else group=='Section base'
        for ob in s.objects:
            if ob.type=='LIGHT' and ob!=sun:ob.hide_render=key in ('section','aerial')
        # Match the exposure to the deep shade below the vine-covered beams.
        aim(sun,(-.31,-.58,-1.55) if key=='pergola' else (-.65,-1,-1.16))
        s.view_settings.exposure=1.86 if key=='pergola' else .45
        s.camera=s.objects[key]
        s.render.filepath=str(OUT/(key+'.jpg'))
        bpy.ops.render.render(write_still=True)
