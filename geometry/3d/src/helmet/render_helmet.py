import bpy, math, sys, os
from mathutils import Vector
HERE=os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE,'helmet.blend'))
scn=bpy.context.scene
scn.render.engine='CYCLES'; scn.cycles.samples=int(os.environ.get('SAMPLES','24')); scn.cycles.use_denoising=True
scn.render.resolution_x=800; scn.render.resolution_y=600; scn.view_settings.view_transform='AgX'
w=bpy.data.worlds.new('w'); scn.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(0.7,0.7,0.72,1); w.node_tree.nodes['Background'].inputs[1].default_value=0.5
def light(loc,e,s):
    bpy.ops.object.light_add(type='AREA',location=loc); l=bpy.context.object; l.data.energy=e; l.data.size=s; l.rotation_euler=(Vector((0,0,0.3))-l.location).to_track_quat('-Z','Y').to_euler()
light((3,-4,5),900,3); light((-4,3,2),300,3)
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); scn.collection.objects.link(cam); scn.camera=cam; cam.data.lens=60
# 블렌더: x 앞, -y = GLB z(옆), z 위
V={'side':(0.2,-7,0.4),'front':(7,0,0.8),'q':(5,-4.5,3.5),'top':(0.1,-0.5,7),'back':(-5,-3,2),'under':(1,-2,-6)}
for k in sys.argv[sys.argv.index('--views')+1].split(','):
    cam.location=V[k]; cam.rotation_euler=(Vector((0,0,0.35))-cam.location).to_track_quat('-Z','Y').to_euler()
    scn.render.filepath=os.path.join(HERE,f'hm_{k}.png'); bpy.ops.render.render(write_still=True)
print('done')
