# 선수용 로드 헬멧 (카스크 프로톤 아이콘의 공식 앞 · 옆 · 뒤 사진을 보고 비례와 통풍구 배치를 맞춤. 로고는 넣지 않음)
# 실행: blender -b -P build_helmet_pro.py -- --out ../../helmet.glb   (head_hl.npy: 라이더 머리 정점을 헬멧 좌표로 옮긴 것)
# 좌표: 머리 반경 = 1, x 앞 · y 위 · z 옆. 사진 좌표계(P)에서 만들고 마지막에 앞을 TILT 만큼 들어 머리에 씌움
import math, os, sys
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else os.path.join(HERE, 'helmet.glb')
D = math.pi / 180
bpy.ops.wm.read_factory_settings(use_empty=True)
COL = bpy.context.scene.collection

S, KY, YTOP, TILT = 0.0087, 0.86, 1.27, 12 * D
def X(px): return (px - 607) * S - 1.5
def Y(py): return YTOP - (py - 215) * S * KY


def pchip(xs, ys):
    """단조 3차 보간"""
    xs, ys = np.array(xs, float), np.array(ys, float)
    if xs[0] > xs[-1]: xs, ys = xs[::-1], ys[::-1]
    h = np.diff(xs); d = np.diff(ys) / h; m = np.zeros(len(xs))
    for i in range(1, len(xs) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    m[0], m[-1] = d[0], d[-1]
    def f(x):
        x = min(max(x, xs[0]), xs[-1]); i = min(int(np.searchsorted(xs, x, 'right')) - 1, len(h) - 1); t = (x - xs[i]) / h[i]
        return float((1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h[i] * m[i] + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h[i] * m[i + 1])
    return f


# 옆 사진에서 읽은 윗선 · 아랫단, 위에서 본 반폭. 양 끝이 둥글게 닫히므로 각도 u (0 앞 → 1 뒤) 로 표를 만듦
P0, P1 = 607, 940
def px(u): return (P0 + P1) / 2 + (P1 - P0) / 2 * math.cos(math.pi * u)
def U(p): return math.acos(max(-1, min(1, (p - (P0 + P1) / 2) / ((P1 - P0) / 2)))) / math.pi
def tab(rows): return pchip([U(a) for a, _ in rows], [b for _, b in rows])
top = tab([(607, 330), (611, 306), (620, 281), (640, 252), (665, 234), (700, 222), (750, 215), (800, 219), (850, 239), (880, 261), (910, 300), (930, 343), (938, 368), (940, 379)])
bot = tab([(607, 330), (611, 352), (620, 374), (640, 393), (665, 396), (700, 388), (750, 378), (800, 390), (850, 404), (880, 405), (910, 401), (930, 393), (938, 386), (940, 379)])
wid = tab([(607, 0), (611, .36), (620, .60), (640, .80), (680, .97), (740, 1.07), (800, 1.07), (850, .99), (890, .82), (915, .62), (930, .41), (937, .22), (940, 0)])
A1 = 114 * D


def ss(a, b, x):
    t = min(max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t)


def surf(u, t):
    """t -1 (아랫단 -z) → 0 (꼭대기) → 1"""
    p = px(u); a = t * A1; c = math.cos(a); k = (c - math.cos(A1)) / (1 - math.cos(A1))
    yt, yb = Y(top(u)), Y(bot(u))
    z = wid(u) * math.copysign(abs(math.sin(a)) ** 0.94, a) if a else 0.0
    v = Vector((X(p), yb + (yt - yb) * k, z))
    # 가운데 덮개: 정수리에서 뒤로 넓어지며 살짝 솟고, 뒤 끝은 입술처럼 끊김
    half = 0.26 + 0.30 * ss(840, 680, p)
    f = ss(845, 770, p) * ss(652, 663, p) * (1 - ss(half - 0.05, half + 0.02, abs(z)))
    n = (v - Vector((v.x * 0.6, 0.1, 0))).normalized()
    v += n * 0.045 * f
    # 옆 모서리 선: 이마 옆에서 뒤로 흐르는 각
    return v


def mat(name, color, rough, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Coat Weight'].default_value = coat; return m


M_SHELL = mat('HELMET_shell', (.85, .85, .84), .3, .6); M_EPS = mat('HELMET_eps', (.02, .02, .022), .85); M_TRIM = mat('HELMET_trim', (.02, .02, .022), .5)
MATS = (M_SHELL, M_EPS, M_TRIM)


def new_ob(name, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in MATS: me.materials.append(m)
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob); return ob


def body():
    NX, NP, NB = 210, 170, 20; bm = bmesh.new(); us = [0.012 + 0.976 * i / (NX - 1) for i in range(NX)]
    rows = [[bm.verts.new(surf(u, -1 + 2 * j / NP)) for j in range(NP + 1)] for u in us]
    fl = [[r[0]] + [bm.verts.new(r[0].co.lerp(r[-1].co, k / NB)) for k in range(1, NB)] + [r[-1]] for r in rows]
    for i in range(NX - 1):
        for j in range(NP):
            f = bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1])); f.material_index = 2 if (j < 2 or j >= NP - 2) and 640 < px(us[i]) < 926 else 0
        for k in range(NB):
            f = bm.faces.new((fl[i][k + 1], fl[i + 1][k + 1], fl[i + 1][k], fl[i][k])); f.material_index = 1 if 640 < px(us[i]) < 926 else 0
    for i in (0, NX - 1): bm.faces.new(rows[i][:] + fl[i][-2:0:-1]).material_index = 0
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    return new_ob('body', bm)


def cut(target, c):
    """차집합. 결과가 망가지면 되돌리고 다른 계산법으로 다시"""
    n0 = len(target.data.polygons); keep = target.data.copy()
    bm = bmesh.new(); bm.from_mesh(c.data); nm = sum(not e.is_manifold for e in bm.edges); vol = bm.calc_volume(signed=True)
    if vol < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces); bm.to_mesh(c.data)
    bm.free()
    for solver in ('MANIFOLD', 'EXACT'):
        bo = target.modifiers.new('b', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.solver = solver; bo.object = c
        bpy.context.view_layer.objects.active = target; bpy.ops.object.modifier_apply(modifier=bo.name)
        n = len(target.data.polygons); ok = n > .8 * n0 and n != n0
        print('cut', c.name, solver, n0, '>', n, 'nonmanifold', nm, 'vol %.3f' % vol, '' if ok else 'BROKEN')
        if ok: break
        target.data = keep.copy()
    bpy.data.objects.remove(c)


B = body(); bm = bmesh.new(); bm.from_mesh(B.data); print('cut body nonmanifold', sum(not e.is_manifold for e in bm.edges), bm.calc_volume(signed=True)); bm.free(); tree = BVHTree.FromObject(B, bpy.context.evaluated_depsgraph_get())
R = Matrix.Rotation(TILT, 4, 'Z')                      # P → 머리 좌표
head = np.load(os.path.join(HERE, 'head_hl.npy')); hp = [R.inverted() @ Vector(p) for p in head if p[1] > -.55]
ctr = sum(hp, Vector()) / len(hp); bm = bmesh.new()
for p in hp:
    d = p - ctr; q = ctr + d * 1.03 + d.normalized() * .02; bm.verts.new(q); bm.verts.new((q.x, -2.5, q.z))
r = bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.delete(bm, geom=list({v for v in r['geom_interior'] + r['geom_unused'] if isinstance(v, bmesh.types.BMVert)}), context='VERTS')
for f in bm.faces: f.material_index = 1
hull = new_ob('cavity', bm); HT = BVHTree.FromObject(hull, bpy.context.evaluated_depsgraph_get()); cut(B, hull)

C0 = Vector((0.0, .2, 0))


def rounded(pts, n=3):
    """모서리를 조금 둥글게 (Chaikin, 변 끝쪽만 자름)"""
    for k in range(n):
        q = []; r = .16 if k == 0 else .25
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]; q += [a.lerp(b, r), a.lerp(b, 1 - r)]
        pts = q
    return pts


def dens(pts, st=.05):
    out = []
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]; k = max(1, int((b - a).length / st)); out += [a.lerp(b, j / k) for j in range(k)]
    return out


def vent(name, dirs, depth=.75):
    """dirs: 표면 위 점들. 반지름 방향으로 뚫고 입구 모서리는 셸 색으로 비스듬히 깎음"""
    pts = dens(rounded(dirs)); hit = []
    for p in pts:
        d = (p - C0).normalized(); h = tree.ray_cast(C0 + d * 3, -d)[0]; hit.append((h or p, d))
    n = len(hit); bm = bmesh.new(); rings = []; nr = []
    c = sum((h for h, _ in hit), Vector()) / n
    ar = sum(((hit[k][0] - c).cross(hit[(k + 1) % n][0] - c).dot(hit[k][1]) for k in range(n)))
    for k in range(n):                                  # 입구 테두리의 바깥 방향 (이웃 두 변의 평균)
        t = hit[(k + 2) % n][0] - hit[k - 2][0]; nr.append(t.cross(hit[k][1]).normalized() * (1 if ar > 0 else -1))
    for off, gr in ((.10, .06), (.004, .022), (-.022, 0), (-depth, -.012)):
        rings.append([bm.verts.new(h + d * off + nr[k] * gr) for k, (h, d) in enumerate(hit)])
    for i in range(3):
        for k in range(n):
            f = bm.faces.new((rings[i][k], rings[i][(k + 1) % n], rings[i + 1][(k + 1) % n], rings[i + 1][k])); f.material_index = 0 if i < 2 else 1
    caps = [bm.faces.new(rings[0][::-1]), bm.faces.new(rings[-1])]
    for f in caps: f.material_index = 1
    bmesh.ops.triangulate(bm, faces=caps)
    return new_ob(name, bm)


def side(pp, e):
    out = []
    for a, b in pp:
        o = Vector((X(a), Y(b), e * 3)); h = tree.ray_cast(o, Vector((0, 0, -e)))[0]
        if h is None: h = tree.find_nearest(Vector((X(a), Y(b), e * .3)))[0]
        out.append(h)
    return out if e > 0 else out[::-1]


def rear(pp):
    out = []
    for a, b in pp:
        q = Vector((-3, Y(b + 10), (a - 256) * S)); h = tree.ray_cast(q, Vector((1, 0, 0)))[0]; out.append(h or tree.find_nearest(Vector((-1, q.y, q.z)))[0])
    return out


def ang(pp, e=1):
    """(앞에서 옆으로 도는 각, 올려본 각) → 표면"""
    out = []
    for az, el in pp:
        d = Vector((math.cos(el * D) * math.cos(az * D), math.sin(el * D), e * math.cos(el * D) * math.sin(az * D))); out.append(tree.ray_cast(C0 + d * 3, -d)[0])
    return out if e > 0 else out[::-1]


cuts = []
for e in (1, -1):
    cuts += [
        vent('B', side([(806, 254), (824, 249), (852, 256), (886, 282), (914, 320), (929, 352), (915, 347), (884, 313), (850, 285)], e)),
        vent('C', side([(742, 291), (762, 284), (800, 286), (846, 294), (878, 320), (906, 353), (882, 364), (832, 359), (784, 338)], e)),
        vent('D', side([(900, 374), (917, 369), (933, 372), (934, 381), (921, 389), (903, 389)], e), .6),
        vent('E', side([(655, 284), (671, 269), (712, 270), (701, 294), (688, 294)], e)),
        vent('F', side([(627, 322), (639, 295), (668, 303), (702, 318), (698, 336), (668, 353), (634, 343)], e)),
        vent('A', ang([(3.5, 13), (11, 24), (17, 38), (21, 54), (33, 66), (54, 66), (44, 52), (31, 36), (19, 20), (8, 9)], e)),
    ]
cuts.append(vent('V', ang([(-7, 14), (0, 18), (7, 14), (6, 9), (0, 5.5), (-6, 9)][::-1]), .6))
cuts.append(vent('G', ang([(0, 47), (9, 56), (24, 70), (0, 74), (-24, 70), (-9, 56)][::-1])))
cuts.append(vent('R1', rear([(207, 224), (305, 224), (301, 239), (211, 239)])))
cuts.append(vent('R2', rear([(208, 251), (304, 251), (281, 298), (231, 298)])))
for c in cuts: cut(B, c)

# 안쪽 보강 프레임: 통풍구 속으로 보이는 얇은 다리
def strut(name, pts, a, b):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for k, q in enumerate(pts): sp.points[k].co = (*q, 1)
    cu.bevel_depth = a; cu.bevel_resolution = 2; cu.materials.append(M_TRIM); ob = bpy.data.objects.new(name, cu); COL.objects.link(ob); return ob


extra = []
for x0, lim in ((.92, 62), (.42, 74), (-.62, 74)):
    pts = []
    for a in np.linspace(-lim, lim, 40):
        d = Vector((0, math.cos(a * D), math.sin(a * D))); o = Vector((x0, .2, 0)); h = tree.ray_cast(o + d * 3, -d)[0]; i = HT.ray_cast(o + d * 3, -d)[0]
        if h: pts.append(h - d * min(.11, ((h - i).length * .55) if i else .11))
    extra.append(strut(f'strut{x0}', pts, .024, 0))

for p in B.data.polygons: p.use_smooth = True
bm = bmesh.new(); bm.from_mesh(B.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
for ed in bm.edges:
    if len(ed.link_faces) == 2 and ed.calc_face_angle(0) > 32 * D: ed.smooth = False
bm.to_mesh(B.data); bm.free()
for o in [B] + extra: o.data.transform(R)
parts = [B] + extra

# 리텐션: 뒤통수 크래들 + 다이얼 + 셸로 올라가는 V 자 지지대 (머리 좌표)
hc = head.mean(0); hc2 = head[head[:, 1] > -.55].mean(0); sl = head[(head[:, 1] > -.52) & (head[:, 1] < -.36)]; cr = []
for a in np.linspace(128, 232, 44):
    d = np.array([math.cos(a * D), math.sin(a * D)]); rr = np.percentile((sl[:, [0, 2]] - hc2[[0, 2]]) @ d, 99.5); cr.append(Vector((hc2[0] + d[0] * (rr + .04), -.44 + .10 * abs(a - 180) / 60, hc2[2] + d[1] * (rr + .04))))
for dy in (-.03, .0, .03): parts.append(strut(f'cr{dy}', [q + Vector((0, dy, 0)) for q in cr], .026, 0))
m = len(cr) // 2; back = cr[m]
for e in (-1, 1):
    for k, up in ((7, .30), (20, .34)):
        q = cr[m + e * k]; parts.append(strut('v', [q, q + Vector((-.03, up * .5, 0)), q + Vector((.0, up, -e * .04))], .022, 0))
bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=.125, radius2=.112, depth=.075)
for v in bm.verts:
    if round(math.atan2(v.co.y, v.co.x) / (2 * math.pi / 40)) % 2: v.co.x *= .94; v.co.y *= .94
for f in bm.faces: f.material_index = 2
dob = new_ob('dial', bm); dob.data.transform(Matrix.Translation(back + Vector((-.045, 0, 0))) @ Matrix.Rotation(-90 * D, 4, 'Y')); parts.append(dob)

bt = BVHTree.FromObject(B, bpy.context.evaluated_depsgraph_get()); bad = 0
for p in head[head[:, 1] > .1]:
    loc, n, i, dist = bt.find_nearest(Vector(p)); bad += (Vector(p) - loc).dot(n) < -1e-3
print('head points inside shell:', bad)
bpy.ops.object.select_all(action='DESELECT')
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = B; bpy.ops.object.convert(target='MESH'); bpy.ops.object.join()
H = bpy.context.view_layer.objects.active; H.name = H.data.name = 'helmet'
H.data.transform(Matrix.Rotation(90 * D, 4, 'X')); print('tris', sum(len(p.vertices) - 2 for p in H.data.polygons))
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True, export_yup=True, export_normals=True, export_materials='EXPORT', export_texcoords=False)
print('saved', OUT, os.path.getsize(OUT))
if '--png' in sys.argv:                                 # 확인용: 옆 · 앞 사선 · 뒤 · 위
    png = sys.argv[sys.argv.index('--png') + 1]; sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 24; sc.cycles.use_denoising = False
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.8, .8, .8, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .7
    l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'SUN')); l.data.energy = 2.2; l.rotation_euler = (.5, .3, .4); COL.objects.link(l)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); COL.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = 3.5
    sc.render.resolution_x = sc.render.resolution_y = 620; sc.view_settings.view_transform = 'Standard'
    for k, d in enumerate(((0, -1, 0), (1, -.75, .35), (-1, 0, .12), (1, 0, .3), (.15, 0, 1))):
        d = Vector(d).normalized(); cam.location = d * 8 + Vector((0, 0, .35)); cam.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); sc.render.filepath = f'{png}{k}.png'; bpy.ops.render.render(write_still=True)
