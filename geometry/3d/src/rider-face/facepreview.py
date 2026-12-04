import bpy, sys, os, numpy as np, math
from mathutils import Vector
sys.path.insert(0,'/home/claude/head')
from glbio import rider
j,binc,prim,P,N,I,hw=rider('/home/claude/head/rider.glb')
col=np.load('/home/claude/head/facecol.npy')
bpy.ops.wm.read_factory_settings(use_empty=True)
Pb=np.c_[P[:,0],-P[:,2],P[:,1]]
me=bpy.data.meshes.new('b'); me.from_pydata(Pb.tolist(),[],I.tolist()); me.update()
ca=me.color_attributes.new('col','FLOAT_COLOR','POINT'); ca.data.foreach_set('color',np.c_[col,np.ones(len(col))].ravel().astype(np.float32))
for p in me.polygons: p.use_smooth=True
ob=bpy.data.objects.new('b',me); bpy.context.scene.collection.objects.link(ob)
m=bpy.data.materials.new('skin'); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']
at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='col'; mu=nt.nodes.new('ShaderNodeMix'); mu.data_type='RGBA'; mu.blend_type='MULTIPLY'; mu.inputs['Factor'].default_value=1
mu.inputs[6].default_value=(0.571,0.347,0.231,1); nt.links.new(at.outputs['Color'],mu.inputs[7]); nt.links.new(mu.outputs[2],b.inputs['Base Color']); b.inputs['Roughness'].default_value=0.55
me.materials.append(m)
scn=bpy.context.scene; scn.render.engine='CYCLES'; scn.cycles.samples=24; scn.cycles.use_denoising=True; scn.render.resolution_x=600; scn.render.resolution_y=600; scn.view_settings.view_transform='AgX'
w=bpy.data.worlds.new('w'); scn.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[1].default_value=0.6
bpy.ops.object.light_add(type='AREA',location=(0.5,-1.0,2.0)); l=bpy.context.object; l.data.energy=60; l.data.size=1; l.rotation_euler=(Vector((0,0,1.6))-l.location).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); scn.collection.objects.link(cam); scn.camera=cam; cam.data.lens=85
c=Vector((0,-0.05,1.61))
for k,loc in {'front':(0,-0.8,0.02),'side':(0.8,-0.05,0.02),'q':(0.55,-0.6,0.08),'back':(-0.4,0.7,0.1)}.items():
    cam.location=c+Vector(loc); cam.rotation_euler=(c-cam.location).to_track_quat('-Z','Y').to_euler()
    scn.render.filepath=f'/home/claude/head/f_{k}.png'; bpy.ops.render.render(write_still=True)
