"""Web viewer export. Use the un-bevelled cutaway to keep the download small."""
import bpy
from model import OUT
bpy.ops.wm.open_mainfile(filepath=str(OUT/'interior.blend'))
bpy.ops.preferences.addon_enable(module='io_scene_gltf2')
for a in bpy.context.scene.objects:
    a.select_set(a.type=='MESH' and not a.hide_viewport and a.name!='Ground')
bpy.ops.export_scene.gltf(filepath=str(OUT/'interior.glb'),export_format='GLB',
                          use_selection=True,export_apply=False,export_yup=True)
