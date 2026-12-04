import bpy, math, sys, os
from mathutils import Vector
HERE=os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE,'quoc-m3-pro.blend'))
scn=bpy.context.scene
for o in list(scn.objects):
    if o.name!='QUOC_M3_Pro_R': bpy.data.objects.remove(o)
scn.render.engine='CYCLES'; scn.cycles.samples=int(os.environ.get('SAMPLES','48')); scn.cycles.use_denoising=True
try: scn.cycles.denoiser='OPENIMAGEDENOISE'
except Exception: pass
scn.render.resolution_x=1200; scn.render.resolution_y=760
scn.view_settings.view_transform='AgX'
w=bpy.data.worlds.new('w'); scn.world=w; w.use_nodes=True
bg=w.node_tree.nodes['Background']; bg.inputs[0].default_value=(0.78,0.78,0.80,1); bg.inputs[1].default_value=0.35
# 바닥
bpy.ops.mesh.primitive_plane_add(size=4, location=(0.14,0,-0.0165))
fl=bpy.context.object; m=bpy.data.materials.new('floor'); m.use_nodes=True
m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(0.55,0.53,0.5,1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=0.8; fl.data.materials.append(m)
def light(loc,energy,size):
    bpy.ops.object.light_add(type='AREA',location=loc); l=bpy.context.object; l.data.energy=energy; l.data.size=size
    d=Vector((0.14,0,0.04))-l.location; l.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
light((0.3,-0.6,0.7),30,0.8); light((-0.4,0.5,0.5),14,1.0); light((0.6,0.4,0.2),8,0.5)
if os.environ.get('NONORMAL'):
    for m in bpy.data.materials:
        if m.node_tree:
            for n in m.node_tree.nodes:
                if n.type=='NORMAL_MAP': n.inputs['Strength'].default_value=0
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); scn.collection.objects.link(cam); scn.camera=cam; cam.data.lens=70
views={'lateral':(0.14,-0.62,0.10),'medial':(0.14,0.62,0.12),'front34':(0.55,-0.38,0.30),'rear34':(-0.30,-0.34,0.28),'top':(0.14,-0.05,0.65),'bottom':(0.14,-0.08,-0.6)}
sel=sys.argv[sys.argv.index('--views')+1].split(',') if '--views' in sys.argv else list(views)
for k in sel:
    cam.location=views[k]; t=Vector((0.14,0,0.035)); cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler()
    fl.hide_render = (k=='bottom')
    scn.render.filepath=os.path.join(HERE,'r_'+k+'.png'); bpy.ops.render.render(write_still=True)
print('done')
