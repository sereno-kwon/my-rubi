# 블렌더(bpy)로 에어로 로드 헬멧을 처음부터 만들어 GLB로 내보냄. 특정 제품 형상 · 로고는 아님
# 실행: python3 build_helmet.py --out ../../helmet.glb   (head_hl.npy: 라이더 머리 정점을 헬멧 좌표로 옮긴 것, head_to_hl.py 로 만듦)
#
# 만드는 방식
#  1) 옆선(윗선 높이) · 평면(최대 반폭) · 아랫단 높이 세 곡선으로 단면을 로프트한 바깥 셸 + 아랫단끼리 이은 바닥 → 닫힌 덩어리
#  2) 라이더 머리 모양(볼록 껍질 + 여유)을 그대로 파낸 안쪽 공간 → 앞 · 옆은 얇고 꼬리는 꽉 찬 EPS (실제 헬멧처럼)
#  3) 꼬리를 수직으로 잘라낸 캄 테일 면, 이마 흡입구, 정수리 NACA 덕트 2개, 옆 디자인 홈, 꼬리면 배출구 2개
# 좌표: 머리 반경 = 1, x 앞 · y 위 · z 옆 (3D 보기 헬멧 그룹 hl 과 같음). 마지막에 블렌더 좌표(x, -z, y)로 바꿔 내보냄
import math
import os
import sys
import numpy as np
import bpy
import bmesh
from mathutils import Matrix, Vector
from scipy.interpolate import PchipInterpolator as Pc
from scipy.spatial import ConvexHull

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(HERE, 'helmet.glb')
D = math.pi / 180
bpy.ops.wm.read_factory_settings(use_empty=True)
COL = bpy.context.scene.collection

# ───────── 형상 곡선 (x: 앞 1.38 → 꼬리 -1.62) ─────────
XF, XR, XK = 1.38, -1.64, -1.55          # 앞 끝, 로프트 꼬리 끝, 캄 테일 자르는 위치
_ytop = Pc([-1.64, -1.3, -1.0, -0.6, -0.1, 0.35, 0.8, 0.98, 1.38], [0.26, 0.50, 0.72, 0.93, 1.10, 1.15, 1.09, 1.0, 0.95])
_w = Pc([-1.64, -1.3, -0.9, -0.4, 0.1, 0.6, 0.98, 1.38], [0.24, 0.50, 0.76, 0.94, 1.02, 1.0, 0.9, 0.9])
_ye = Pc([-1.64, -1.3, -0.9, -0.4, 0.0, 0.4, 0.7, 1.0, 1.38], [-0.22, -0.20, -0.12, 0.02, 0.08, 0.10, 0.22, 0.36, 0.42])


def ytop(x): return float(_ytop(x))
def ye(x): return float(_ye(x))


XC = 0.98          # 여기서부터 앞 끝까지 둥글게 모음


def capf(x):
    return math.sqrt(max(0.0, 1 - ((x - XC) / (XF - XC)) ** 2)) if x > XC else 1.0


def surf(x, ph):
    """바깥면: ph -90° (아랫단, -z) → 0 (꼭대기) → +90° (아랫단, +z)"""
    s, c = math.sin(ph), math.cos(ph)
    w = float(_w(x)) * capf(x)
    top, e = ytop(x), ye(x)
    h = max(top - e, 0.0) * capf(x) ** 0.75
    z = w * math.copysign(abs(s) ** 0.97, s)
    y = e + h * abs(c) ** 1.0
    return Vector((x, y, z))


def surf_n(x, ph):
    e = 1e-3
    p = surf(x, ph)
    dx = surf(x + e, ph) - surf(x - e, ph)
    dp = surf(x, ph + e) - surf(x, ph - e)
    n = dp.cross(dx)
    if n.length < 1e-9:
        n = Vector((1, 0, 0))
    n.normalize()
    if n.dot(p - Vector((x - 0.3, ye(x) + 0.3, 0))) < 0:
        n = -n
    return p, n


def mat(name, color, rough, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if coat:
        b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = 0.4
    return m


M_SHELL = mat('HELMET_shell', (0.27, 0.28, 0.29), 0.6, coat=0.1)   # 3D 보기에서는 앱의 무광 그레이(M.helmet)로 바뀜
M_EPS = mat('HELMET_eps', (0.03, 0.03, 0.033), 0.85)
M_TRIM = mat('HELMET_trim', (0.02, 0.02, 0.022), 0.5)


# ───────── 1) 닫힌 덩어리 ─────────
def build_body():
    NX, NP, NB = 150, 96, 24
    xs = [XR + (XF - XR) * (0.5 - 0.5 * math.cos(math.pi * i / (NX - 1))) for i in range(NX)]
    bm = bmesh.new()
    rows = [[bm.verts.new(surf(x, (-90 + 180 * j / NP) * D)) for j in range(NP + 1)] for x in xs]
    floors = []
    for i in range(NX):
        a, b = rows[i][0].co, rows[i][-1].co
        floors.append([rows[i][0]] + [bm.verts.new(a.lerp(b, k / NB)) for k in range(1, NB)] + [rows[i][-1]])
    shell_f, trim_f = [], []
    for i in range(NX - 1):
        for j in range(NP):
            try:
                f = bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
            except ValueError:
                continue
            (trim_f if j < 2 or j >= NP - 2 else shell_f).append(f)
        for k in range(NB):
            try:
                bm.faces.new((floors[i][k + 1], floors[i + 1][k + 1], floors[i + 1][k], floors[i][k]))
            except ValueError:
                continue
    try:
        bm.faces.new(rows[0][:] + floors[0][-2:0:-1])     # 꼬리 끝 막음
    except ValueError:
        pass
    for f in bm.faces:
        f.material_index = 1
    for f in shell_f:
        f.material_index = 0
    for f in trim_f:
        f.material_index = 2
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    me = bpy.data.meshes.new('body'); bm.to_mesh(me); bm.free()
    for m in (M_SHELL, M_EPS, M_TRIM):
        me.materials.append(m)
    ob = bpy.data.objects.new('body', me); COL.objects.link(ob)
    return ob


def mesh_obj(name, verts, faces, m):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces]); me.update()
    me.materials.append(m)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob)
    return ob


def boolean(target, cutter):
    """차집합. 결과가 망가지면(면 수가 크게 줄면) 되돌리고 건너뜀"""
    before = target.data.copy(); n0 = len(target.data.polygons)
    bo = target.modifiers.new('b', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'; bo.object = cutter
    try:
        bo.material_mode = 'TRANSFER'
    except Exception:
        pass
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=bo.name)
    if len(target.data.polygons) < 0.6 * n0:
        print('boolean skipped (broken result):', cutter.name)
        old = target.data; target.data = before; bpy.data.meshes.remove(old)
    else:
        bpy.data.meshes.remove(before)
    if os.environ.get('HDEBUG'):
        print('step', cutter.name, len(target.data.polygons))
    bpy.data.objects.remove(cutter)


body = build_body()

# ───────── 2) 머리 공간 ─────────
head = np.load(os.path.join(HERE, 'head_hl.npy'))
head = head[head[:, 1] > -0.55]
ctr = head.mean(0)
dv = head - ctr
pts = ctr + dv * 1.035 + dv / np.linalg.norm(dv, axis=1, keepdims=True) * 0.02
low = pts.copy(); low[:, 1] = -2.5
allp = np.vstack([pts, low])
hull = ConvexHull(allp)
boolean(body, mesh_obj('cavity', allp, hull.simplices, M_EPS))


# ───────── 3) 디테일 ─────────
def path_cutter(samples, widths, depth, name, m=M_EPS, K=14):
    """samples: [(점, 법선)], widths: 점마다 반폭. 둥근 사각 단면, 법선 방향 depth=(안, 밖)"""
    bm = bmesh.new(); rings = []
    lo, hi = depth
    n_s = len(samples)
    for i, (p, n) in enumerate(samples):
        q0 = samples[max(0, i - 1)][0]; q1 = samples[min(n_s - 1, i + 1)][0]
        tg = (q1 - q0).normalized(); sd = n.cross(tg).normalized()
        hw = widths[i]
        ring = []
        for k in range(K):
            a = k / K * 2 * math.pi; cs, sn = math.cos(a), math.sin(a)
            sx = hw * math.copysign(abs(cs) ** 0.4, cs)
            sy = (lo + hi) / 2 + (hi - lo) / 2 * math.copysign(abs(sn) ** 0.4, sn)
            ring.append(bm.verts.new(p + sd * sx + n * sy))
        rings.append(ring)
    for i in range(n_s - 1):
        for k in range(K):
            k2 = (k + 1) % K
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob)
    return ob


def ends(n, w, pw=0.5, lo=0.25):
    return [w * max(lo, math.sin(math.pi * (0.03 + 0.94 * i / (n - 1)))) ** pw for i in range(n)]


# 캄 테일: 꼬리를 수직으로 자름 (잘린 면은 셸 색)
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(1.0, 3.0, 3.0), verts=bm.verts); bmesh.ops.translate(bm, vec=(XK - 0.5, 0, 0), verts=bm.verts)
me = bpy.data.meshes.new('kamm'); bm.to_mesh(me); bm.free(); me.materials.append(M_SHELL)
kamm = bpy.data.objects.new('kamm', me); COL.objects.link(kamm)
boolean(body, kamm)

cuts = []
# 이마 흡입구: 앞면을 가로지르는 아치형 슬롯 하나
smp = [surf_n(1.16, ph * D) for ph in np.linspace(-42, 42, 25)]
cuts.append(path_cutter(smp, ends(25, 0.055, 0.35), (-0.45, 0.12), 'intake'))
# 정수리 NACA 덕트: 앞이 좁고 뒤로 넓어지는 얕은 홈 + 뒤 끝 관통구
for e in (-1, 1):
    xs = np.linspace(0.92, 0.30, 22)
    smp = [surf_n(x, e * 22 * D) for x in xs]
    wd = [0.018 + 0.07 * ((0.92 - x) / 0.62) ** 1.6 for x in xs]
    wd[0] = 0.012
    cuts.append(path_cutter(smp, wd, (-0.05, 0.12), f'naca{e}'))
    smp = [surf_n(x, e * 22 * D) for x in np.linspace(0.40, 0.27, 8)]
    cuts.append(path_cutter(smp, ends(8, 0.07, 0.3, 0.6), (-0.6, 0.12), f'nacaout{e}'))
# 옆 디자인 홈: 이마 옆에서 꼬리까지 이어지는 가는 선
for e in (-1, 1):
    xs = np.linspace(0.95, XK + 0.03, 40)
    smp = [surf_n(x, e * (64 - 6 * (0.95 - x) / 2.5) * D) for x in xs]
    cuts.append(path_cutter(smp, ends(40, 0.013, 0.3, 0.3), (-0.022, 0.06), f'groove{e}'))
# 꼬리면 배출구 2개 (가로로 긴 구멍, 머리 공간까지 관통)
for yy in (0.40, 0.14):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    hz = 0.36 if yy > 0.3 else 0.30
    bmesh.ops.scale(bm, vec=(0.75, 0.085, 2 * hz), verts=bm.verts); bmesh.ops.translate(bm, vec=(XK + 0.17, yy, 0), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=[ed for ed in bm.edges if abs(ed.verts[0].co.x - ed.verts[1].co.x) > 0.5], offset=0.035, segments=4, affect='EDGES')
    me = bpy.data.meshes.new('exh'); bm.to_mesh(me); bm.free(); me.materials.append(M_EPS)
    ob = bpy.data.objects.new('exh', me); COL.objects.link(ob); cuts.append(ob)
for c in cuts:
    boolean(body, c)

for p in body.data.polygons:
    p.use_smooth = True
bm = bmesh.new(); bm.from_mesh(body.data)
for ed in bm.edges:
    if len(ed.link_faces) == 2 and ed.calc_face_angle(0) > math.radians(42):
        ed.smooth = False
bm.to_mesh(body.data); bm.free()
parts = [body]

# 리텐션: 뒤통수를 감싸는 크래들 + 다이얼 (머리 정점 기준)
sl = head[(head[:, 1] > -0.42) & (head[:, 1] < -0.28)]
cr = []
for a in np.linspace(118, 242, 36):
    d = np.array([math.cos(a * D), math.sin(a * D)])
    rr = np.percentile((sl[:, [0, 2]] - ctr[[0, 2]]) @ d, 99.5)
    cr.append(Vector((ctr[0] + d[0] * (rr + 0.035), -0.35, ctr[2] + d[1] * (rr + 0.035))))
cu = bpy.data.curves.new('cradle', 'CURVE'); cu.dimensions = '3D'
sp = cu.splines.new('NURBS'); sp.points.add(len(cr) - 1)
for k, q in enumerate(cr):
    sp.points[k].co = (q.x, q.y, q.z, 1)
sp.use_endpoint_u = True; sp.order_u = 4
cu.bevel_depth = 0.028; cu.bevel_resolution = 2
cu.materials.append(M_TRIM)
cob = bpy.data.objects.new('cradle', cu); COL.objects.link(cob); parts.append(cob)
back = cr[len(cr) // 2]
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=36, radius1=0.12, radius2=0.11, depth=0.07)
for v in bm.verts:
    a = math.atan2(v.co.y, v.co.x)
    if math.hypot(v.co.x, v.co.y) > 0.1 and round(a / (2 * math.pi / 36)) % 2:
        v.co.x *= 0.93; v.co.y *= 0.93
me = bpy.data.meshes.new('dial'); bm.to_mesh(me); bm.free(); me.materials.append(M_TRIM)
dob = bpy.data.objects.new('dial', me); COL.objects.link(dob)
dob.location = back + Vector((-0.03, 0, 0)); dob.rotation_euler = (0, math.radians(-90), 0)
for p in me.polygons:
    p.use_smooth = True
parts.append(dob)

# 확인: 머리 정점이 헬멧 덩어리 안에 들어가는지
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
bad = 0
for p in head[head[:, 1] > 0.0]:
    loc, n, idx, dist = bvh.find_nearest(Vector(p))
    if loc is not None and (Vector(p) - loc).dot(n) < -1e-4:
        bad += 1
print('head points inside helmet material:', bad)

bpy.ops.object.select_all(action='DESELECT')
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = body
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
