"""1단계: MPFB 로 라이더 몸과 뼈대를 만들어 ../../../../../work/human.blend 로 저장 (blender -b -P human.py -- 출력.blend)"""
import bpy, sys, importlib, addon_utils
OUT = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_homefile(use_empty=True)
name = [m.__name__ for m in addon_utils.modules() if 'mpfb' in m.__name__][0]; addon_utils.enable(name)
HS = importlib.import_module(name + '.services.humanservice').HumanService
TS = importlib.import_module(name + '.services.targetservice').TargetService
info = TS.get_default_macro_info_dict(); info.update(gender=1.0, age=0.52, muscle=0.66, weight=0.40, proportions=0.72, height=0.55); info['race'] = dict(asian=0.6, caucasian=0.4, african=0.0)
h = HS.create_human(mask_helpers=False, detailed_helpers=True, extra_vertex_groups=True, feet_on_ground=True, scale=0.1, macro_detail_dict=info)
rig = HS.add_builtin_rig(h, 'game_engine', import_weights=True)
TS.bake_targets(h) if hasattr(TS, 'bake_targets') else None
print('VERTS', len(h.data.vertices), 'MODS', [(m.name, m.type) for m in h.modifiers], 'KEYS', h.data.shape_keys and len(h.data.shape_keys.key_blocks))
print('GROUPS', [g.name for g in h.vertex_groups][:400]); print('UV', [u.name for u in h.data.uv_layers]); print('DIM', h.dimensions[:])
h.name = 'Human'; rig.name = 'Rig'; bpy.ops.wm.save_as_mainfile(filepath=OUT)
# 자세 추출용 임시 GLB (몸만). 이 파일을 3D 보기에 넣어 자전거 자세의 뼈 행렬을 받아 옴 (README 참고)
import bmesh, os
gi = h.vertex_groups['body'].index; bm = bmesh.new(); bm.from_mesh(h.data); dl = bm.verts.layers.deform.active
bmesh.ops.delete(bm, geom=[v for v in bm.verts if gi not in v[dl]], context='VERTS'); bm.to_mesh(h.data); bm.free()
bpy.ops.export_scene.gltf(filepath=os.path.splitext(OUT)[0] + '.glb', export_format='GLB', export_yup=True, export_animations=False)
