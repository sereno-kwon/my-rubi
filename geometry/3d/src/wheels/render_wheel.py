# 확인용 Cycles 렌더: python3 render_wheel.py --set sc-4 --views side,q34,hub
import bpy, math, sys, os
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
key = sys.argv[sys.argv.index('--set') + 1]
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, f'wheel-{key}.blend'))
scn = bpy.context.scene
for o in scn.objects:
    o.hide_render = o.name != os.environ.get('WHEEL', 'rear')
scn.render.engine = 'CYCLES'; scn.cycles.samples = int(os.environ.get('SAMPLES', '24')); scn.cycles.use_denoising = True
scn.render.resolution_x = 1000; scn.render.resolution_y = 760
scn.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.8, 0.78, 0.76, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.35
def light(loc, e, s):
    bpy.ops.object.light_add(type='AREA', location=loc); l = bpy.context.object; l.data.energy = e; l.data.size = s
    l.rotation_euler = (Vector((0, 0, 0)) - l.location).to_track_quat('-Z', 'Y').to_euler()
light((0.6, -1.2, 0.9), 50, 1.2); light((-0.9, 0.6, 0.5), 20, 1.2)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scn.collection.objects.link(cam); scn.camera = cam
# GLB 휠 좌표 z(액슬) = 블렌더 -Y. 드라이브 쪽(+z) = 블렌더 -Y
views = {'side': ((0, -1.6, 0), (0, 0, 0), 50), 'q34': ((0.9, -1.0, 0.35), (0, 0, 0.05), 50), 'hub': ((0.12, -0.16, 0.07), (0, 0, 0), 50),
         'hubL': ((-0.12, 0.16, 0.07), (0, 0, 0), 50), 'rim': ((0.0, -0.32, 0.36), (0, 0, 0.29), 50)}
sel = sys.argv[sys.argv.index('--views') + 1].split(',')
for k in sel:
    loc, tgt, lens = views[k]
    cam.location = loc; cam.data.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scn.render.filepath = os.path.join(HERE, f'r_{key}_{os.environ.get("WHEEL","rear")}_{k}.png'); bpy.ops.render.render(write_still=True)
print('done')
