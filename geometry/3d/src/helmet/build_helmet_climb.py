# 블렌더(bpy)로 로드 헬멧(가벼운 클라이밍 타입: 크고 많은 통풍구)을 만들어 GLB로 내보냄. 특정 제품 형상 · 로고는 아님
# 실행: python3 build_helmet.py --out ../../helmet.glb
# 좌표: 헬멧 좌표(머리 반경 hr = 1) x = 앞, y = 위, z = 옆. 3D 보기의 헬멧 그룹(hl)과 같은 축 · 단위라서 hr 배로 키워 씀
#  마지막에 블렌더 좌표(x, -z, y)로 바꿔 내보내면 GLB 안에서 다시 x 앞 · y 위 · z 옆이 됨
import math
import os
import sys
import numpy as np
import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(HERE, 'helmet.glb')
D = math.pi / 180
bpy.ops.wm.read_factory_settings(use_empty=True)

# 셸 바깥면: 앞뒤 반경 A(앞 1.30, 뒤 1.42), 위 B, 옆 C. 헬멧 두께(EPS) T
AF, AR, B, C, T = 1.29, 1.38, 1.13, 1.07, 0.15


def A(ca):
    return AF + (AR - AF) * (1 - ca) / 2


from scipy.interpolate import PchipInterpolator
# 아랫단 높이(각도 0 = 앞, 90 = 옆, 180 = 뒤): 이마에서 높고, 관자놀이로 내려왔다가 귀 위에서 살짝 올라가고, 뒤통수로 내려감
_RIM = PchipInterpolator([0, 28, 55, 72, 88, 104, 124, 150, 180], [0.40, 0.34, 0.16, 0.08, 0.16, 0.12, -0.04, -0.17, -0.22])


def rim_y(al):
    a = (al / D) % 360
    if a > 180:
        a = 360 - a
    return float(_RIM(a))


def surf(al, th, scale=1.0):
    """al: 0 = 앞, 180 = 뒤 (위에서 봐서 반시계: +z 쪽이 90) / th: 꼭대기 0 → 아래"""
    ca, sa = math.cos(al), math.sin(al)
    st, ct = math.sin(th), math.cos(th)
    # 위를 조금 납작하게, 뒤를 조금 각지게
    x = A(ca) * st * ca
    y = B * ct * (1 - 0.06 * st * st) + (0.05 * ca * ca * st if ca < 0 else 0)
    z = C * st * sa
    return Vector((x, y, z)) * scale


def th_max(al):
    yv = rim_y(al)
    return math.acos(max(-0.6, min(0.95, yv / B)))


def build_shell():
    NA, NT = 128, 44
    bm = bmesh.new()
    rows = []
    for i in range(NA):
        al = i / NA * 2 * math.pi
        tm = th_max(al)
        row = []
        for j in range(NT + 1):
            th = tm * (j / NT) ** 0.9
            row.append(bm.verts.new(surf(al, th)))
        rows.append(row)
    top = bm.verts.new(surf(0, 0))
    for i in range(NA):
        i2 = (i + 1) % NA
        bm.faces.new((top, rows[i2][1], rows[i][1]))
        for j in range(1, NT):
            bm.faces.new((rows[i][j], rows[i2][j], rows[i2][j + 1], rows[i][j + 1]))
    # 꼭대기 부채꼴 첫 줄 정리: rows[*][0] 은 꼭대기와 같은 점이라 지움
    for i in range(NA):
        if rows[i][0].is_valid and not rows[i][0].link_faces:
            bm.verts.remove(rows[i][0])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    # 바깥 법선 확인
    f = max(bm.faces, key=lambda f: f.calc_center_median().y)
    if f.normal.y < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new('shell'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('shell', me); bpy.context.scene.collection.objects.link(ob)
    return ob


def mat(name, color, rough, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if coat:
        b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = 0.12
    return m


M_SHELL = mat('HELMET_shell', (0.83, 0.83, 0.8), 0.3, coat=0.6)
M_EPS = mat('HELMET_eps', (0.035, 0.035, 0.038), 0.85)
M_TRIM = mat('HELMET_trim', (0.02, 0.02, 0.022), 0.45)


def slice_point(zf, t):
    """z = zf·C 단면에서 앞(0°)→위(90°)→뒤(180°) 각도 t 의 바깥면 점과 법선 (기존 3D 보기 통풍구와 같은 매개변수)"""
    z0 = zf * C
    sc = math.sqrt(max(1e-6, 1 - zf * zf))
    ct, st = math.cos(t), math.sin(t)
    a = A(ct)
    p = Vector((a * sc * ct, B * sc * st + (0.05 * ct * ct * sc if ct < 0 else 0), z0))
    n = Vector((p.x / (a * a), p.y / (B * B), p.z / (C * C))).normalized()
    tg = Vector((-a * st, B * ct, 0)).normalized()
    return p, n, tg


def surf_normal(al, th):
    e = 1e-3
    p = surf(al, th)
    da = surf(al + e, th) - surf(al - e, th)
    dt = surf(al, th + e) - surf(al, th - e)
    n = dt.cross(da).normalized()
    if n.dot(p) < 0:
        n = -n
    return p, n


def path_cutter(samples, w, name, depth=(-0.35, 0.10), taper=0.5):
    """samples: [(점, 법선), ...] 바깥면 위 길. 둥근 사각 단면(반폭 w)으로 셸을 관통하는 자르개"""
    K = 12
    bm = bmesh.new()
    rings = []
    m = len(samples)
    lo, hi = depth
    for i, (p, n) in enumerate(samples):
        u = i / (m - 1)
        q0 = samples[max(0, i - 1)][0]; q1 = samples[min(m - 1, i + 1)][0]
        tg = (q1 - q0).normalized()
        sd = n.cross(tg).normalized()
        hw = max(0.012, w * math.sin(math.pi * (0.04 + 0.92 * u)) ** taper)
        ring = []
        for k in range(K):
            ang = k / K * 2 * math.pi
            cs, sn = math.cos(ang), math.sin(ang)
            sx = hw * np.sign(cs) * abs(cs) ** 0.35
            sy = (lo + hi) / 2 + (hi - lo) / 2 * np.sign(sn) * abs(sn) ** 0.35
            ring.append(bm.verts.new(p + sd * sx + n * sy))
        rings.append(ring)
    for i in range(m - 1):
        for k in range(K):
            k2 = (k + 1) % K
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(M_EPS)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def vent_cutter(zf, t0, t1, w, name):
    """앞뒤로 긴 통풍구: z = zf·C 단면을 따라 앞(0°) → 위(90°) → 뒤(180°)"""
    N = 24
    smp = []
    for i in range(N + 1):
        t = (t0 + (t1 - t0) * i / N) * D
        p, n, tg = slice_point(zf, t)
        smp.append((p, n))
    return path_cutter(smp, w, name)


def brow_cutter(a0, a1, dth, w, name):
    """이마 흡입구: 아랫단에서 dth 만큼 위, 좌우로 긴 구멍 (al 각도 범위, 도)"""
    N = 16
    smp = []
    for i in range(N + 1):
        al = (a0 + (a1 - a0) * i / N) * D
        th = th_max(al) - dth
        smp.append(surf_normal(al, th))
    return path_cutter(smp, w, name, taper=0.35)


shell = build_shell()
shell.data.materials.append(M_SHELL); shell.data.materials.append(M_EPS)
sol = shell.modifiers.new('eps', 'SOLIDIFY'); sol.thickness = T; sol.offset = -1; sol.use_rim = True
sol.material_offset = 1; sol.material_offset_rim = 1; sol.use_even_offset = True
bpy.context.view_layer.objects.active = shell
bpy.ops.object.modifier_apply(modifier='eps')

# 통풍구: 가벼운 클라이밍 헬멧 느낌. 크고 많은 앞뒤 채널 + 이마 흡입구 + 뒤 배출구 (다리 폭은 최소 0.09 hr 정도 남김)
VENTS = [(0.0, 9, 82, 0.08), (0.0, 97, 160, 0.074)]
for e in (-1, 1):
    VENTS += [(e * 0.215, 9, 84, 0.08), (e * 0.215, 96, 158, 0.076),
              (e * 0.43, 13, 82, 0.078), (e * 0.43, 98, 152, 0.072),
              (e * 0.635, 26, 78, 0.07), (e * 0.635, 100, 144, 0.064),
              (e * 0.815, 40, 74, 0.052), (e * 0.815, 103, 132, 0.048)]
cutters = [vent_cutter(zf, t0, t1, w, f'cut{k}') for k, (zf, t0, t1, w) in enumerate(VENTS)]
# 이마 쪽은 앞뒤 채널이 아랫단 가까이까지 내려와 흡입구 역할 (가로 흡입구는 채널과 겹쳐 사다리처럼 보여서 뺌)
for k, cutter in enumerate(cutters):
    bo = shell.modifiers.new(f'b{k}', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'; bo.object = cutter
    try:
        bo.material_mode = 'TRANSFER'
    except Exception:
        pass
    bpy.context.view_layer.objects.active = shell
    bpy.ops.object.modifier_apply(modifier=bo.name)
    bpy.data.objects.remove(cutter)
for p in shell.data.polygons:
    p.use_smooth = True
# 통풍구 벽 · 아랫단 등 날카로운 모서리는 각지게
bm = bmesh.new(); bm.from_mesh(shell.data)
for e in bm.edges:
    if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(50):
        e.smooth = False
bm.to_mesh(shell.data); bm.free()

parts = [shell]
# 아랫단 띠 (셸 아래 모서리를 덮는 얇은 트림)
rim_pts = []
for i in range(160):
    al = i / 160 * 2 * math.pi
    rim_pts.append(surf(al, th_max(al)) * 0.995)
cu = bpy.data.curves.new('rim', 'CURVE'); cu.dimensions = '3D'
sp = cu.splines.new('POLY'); sp.points.add(len(rim_pts) - 1)
for k, q in enumerate(rim_pts):
    q2 = q * (1 - T * 0.5 / q.length)
    sp.points[k].co = (q2.x, q2.y - 0.004, q2.z, 1)
sp.use_cyclic_u = True; cu.bevel_depth = 0.032; cu.bevel_resolution = 2
cu.materials.append(M_TRIM)
rob = bpy.data.objects.new('rim', cu); bpy.context.scene.collection.objects.link(rob)
rob.scale = (1, 1, 1); parts.append(rob)
# 리텐션: 뒤통수를 감싸는 크래들 + 다이얼
cr = []
for a in np.linspace(125, 235, 40):
    al = a * D
    p = surf(al, th_max(al))
    cr.append(Vector((p.x * 0.8, -0.30 + 0.05 * math.cos((a - 180) * D * 2), p.z * 0.8)))
cu = bpy.data.curves.new('cradle', 'CURVE'); cu.dimensions = '3D'
sp = cu.splines.new('NURBS'); sp.points.add(len(cr) - 1)
for k, q in enumerate(cr):
    sp.points[k].co = (q.x, q.y, q.z, 1)
sp.use_endpoint_u = True; sp.order_u = 4
cu.bevel_depth = 0.03; cu.bevel_resolution = 2; cu.extrude = 0.0
cu.materials.append(M_TRIM)
cob = bpy.data.objects.new('cradle', cu); bpy.context.scene.collection.objects.link(cob); parts.append(cob)
# 다이얼 (뒤 가운데, 바깥을 향함)
back = cr[len(cr) // 2]
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=36, radius1=0.13, radius2=0.12, depth=0.08)
for v in bm.verts:
    a = math.atan2(v.co.y, v.co.x)
    if math.hypot(v.co.x, v.co.y) > 0.11 and round(a / (2 * math.pi / 36)) % 2:
        v.co.x *= 0.93; v.co.y *= 0.93
me = bpy.data.meshes.new('dial'); bm.to_mesh(me); bm.free(); me.materials.append(M_TRIM)
dob = bpy.data.objects.new('dial', me); bpy.context.scene.collection.objects.link(dob)
dob.location = back + Vector((-0.05, 0, 0)); dob.rotation_euler = (0, math.radians(-90), 0)
for p in me.polygons:
    p.use_smooth = True
parts.append(dob)

# 합치고 좌표 바꿈
bpy.ops.object.select_all(action='DESELECT')
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = shell
bpy.ops.object.convert(target='MESH')
bpy.ops.object.join()
H = bpy.context.view_layer.objects.active; H.name = 'helmet'; H.data.name = 'helmet'
H.data.transform(Matrix.Rotation(math.radians(90), 4, 'X'))
H.matrix_world = Matrix.Identity(4)
print('tris', sum(len(p.vertices) - 2 for p in H.data.polygons))
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=False, export_apply=True, export_tangents=False,
                          export_yup=True, export_normals=True, export_materials='EXPORT', export_texcoords=False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'helmet.blend'))
print('saved', OUT, os.path.getsize(OUT))
