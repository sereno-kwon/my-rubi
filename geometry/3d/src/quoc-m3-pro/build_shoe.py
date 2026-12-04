# 블렌더(bpy)로 QUOC M3 Pro 슈즈를 만들고 GLB로 내보냄. 실행: python3 build_shoe.py
# 모델링은 신발 좌표(mm, x 발끝 / y 위 / z 바깥쪽)에서 하고, 마지막에 블렌더 좌표(x, -z, y)와 미터로 바꿈
import math
import sys
import os
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shape import *  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(HERE, 'quoc-m3-pro.glb')

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
COL = scn.collection


def ring_theta(x, phi):
    tl, tm = theta_ends(x)
    return tl - phi * (tl - (tm - 2 * np.pi))


def surf(x, th, lift=0.0):
    """표면 점과 바깥 법선"""
    e = 0.05
    p = section_point(np.array([x]), np.array([th]))[0]
    px = section_point(np.array([x + e]), np.array([th]))[0] - section_point(np.array([x - e]), np.array([th]))[0]
    pt = section_point(np.array([x]), np.array([th + e * 0.02]))[0] - section_point(np.array([x]), np.array([th - e * 0.02]))[0]
    n = np.cross(px, pt)
    n /= np.linalg.norm(n)
    # 바깥쪽 확인: 단면 중심에서 멀어지는 방향
    zl, zm, c = outline(np.array([x]))
    ctr = np.array([x, yb(x) + 20, c[0]])
    if np.dot(n, p - ctr) < 0:
        n = -n
    return Vector(p + n * lift), Vector(n), Vector(px / np.linalg.norm(px))


# ───────── 재질 ─────────
def img(name, path, noncolor):
    im = bpy.data.images.load(path)
    im.name = name
    if noncolor:
        im.colorspace_settings.name = 'Non-Color'
    return im


def mat(name, color, rough, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if coat:
        b.inputs['Coat Weight'].default_value = coat
        b.inputs['Coat Roughness'].default_value = 0.08
    return m


def shell_mat():
    m = bpy.data.materials.new('QUOC_upper')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tb = nt.nodes.new('ShaderNodeTexImage'); tb.image = img('quoc_base', os.path.join(HERE, 'tex_base.png'), False)
    to = nt.nodes.new('ShaderNodeTexImage'); to.image = img('quoc_orm', os.path.join(HERE, 'tex_orm.png'), True)
    tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img('quoc_normal', os.path.join(HERE, 'tex_normal.png'), True)
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 1.0
    nt.links.new(tb.outputs['Color'], b.inputs['Base Color'])
    nt.links.new(to.outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'], b.inputs['Roughness'])
    nt.links.new(sep.outputs['Blue'], b.inputs['Metallic'])
    nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    return m


M_SHELL = shell_mat()
M_LINING = mat('QUOC_lining', (0.86, 0.855, 0.84), 0.85)
M_INSOLE = mat('QUOC_insole', (0.80, 0.80, 0.79), 0.9)
M_DIAL = mat('QUOC_dial', (0.90, 0.90, 0.895), 0.28, coat=0.3)
M_DIALG = mat('QUOC_dial_grey', (0.55, 0.56, 0.57), 0.4)
M_STEEL = mat('QUOC_cable', (0.72, 0.72, 0.73), 0.32, metal=1.0)
M_RUBBER = mat('QUOC_rubber', (0.025, 0.025, 0.027), 0.82)
M_VENT = mat('QUOC_vent', (0.06, 0.06, 0.065), 0.7)
M_CLEAT = mat('QUOC_cleat', (0.42, 0.43, 0.45), 0.55)
M_TRIM = mat('QUOC_trim', (0.92, 0.92, 0.91), 0.34)


def obj_from_bm(name, bm, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    COL.objects.link(ob)
    return ob


def smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True


# ───────── 겉면(어퍼 + 카본 밑창) ─────────
NS, NR = 118, 124
xs = L * (1 - np.cos(np.pi * np.linspace(0, 1, NS))) / 2
phis = np.linspace(0, 1, NR + 1)
bm = bmesh.new()
uvl = bm.loops.layers.uv.new('UVMap')
grid = []
for x in xs:
    th = ring_theta(x, phis)
    p = section_point(np.full_like(th, x), th)
    grid.append([bm.verts.new(tuple(q)) for q in p])
for i in range(NS - 1):
    for j in range(NR):
        vs = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            continue
        uvs = [(xs[i] / L, phis[j]), (xs[i] / L, phis[j + 1]), (xs[i + 1] / L, phis[j + 1]), (xs[i + 1] / L, phis[j])]
        for lp, uv in zip(f.loops, uvs):
            lp[uvl].uv = uv
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)
# 망가진 면 정리 후 법선 바깥으로
bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.0005)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()
# 바깥 확인: 발등 위쪽 면의 법선이 +y 이어야 함
top = max(bm.faces, key=lambda f: f.calc_center_median().y if f.calc_center_median().x > 200 else -1e9)
if top.normal.y < 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
# 칼라 경계 (테두리 튜브용)
bm.edges.ensure_lookup_table()
bnd = [e for e in bm.edges if e.is_boundary]
shell = obj_from_bm('shell', bm, [M_SHELL, M_LINING])
smooth(shell)
sol = shell.modifiers.new('solid', 'SOLIDIFY')
sol.thickness = 1.3
sol.offset = -1
sol.use_rim = True
sol.material_offset = 1
sol.material_offset_rim = 1
sol.use_even_offset = True


# 칼라 테두리: 경계 루프를 따라 둥근 패딩
def boundary_loop(ob):
    me = ob.data
    bm2 = bmesh.new(); bm2.from_mesh(me)
    edges = [e for e in bm2.edges if e.is_boundary]
    adj = {}
    for e in edges:
        a, b = e.verts
        adj.setdefault(a.index, []).append(b.index)
        adj.setdefault(b.index, []).append(a.index)
    start = edges[0].verts[0].index
    loop, prev, cur = [start], None, start
    while True:
        nx = [n for n in adj[cur] if n != prev]
        if not nx:
            break
        prev, cur = cur, nx[0]
        if cur == start:
            break
        loop.append(cur)
    bm2.verts.ensure_lookup_table()
    pts = [(bm2.verts[i].co.copy(), bm2.verts[i].normal.copy()) for i in loop]
    bm2.free()
    return pts


pts = boundary_loop(shell)
cu = bpy.data.curves.new('collar', 'CURVE'); cu.dimensions = '3D'
sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
for k, (co, n) in enumerate(pts):
    q = co - n * 1.0 + Vector((0, -0.6, 0))
    sp.points[k].co = (q.x, q.y, q.z, 1)
sp.use_cyclic_u = True
cu.bevel_depth = 2.3; cu.bevel_resolution = 4; cu.fill_mode = 'FULL'
collar_ob = bpy.data.objects.new('collar', cu); COL.objects.link(collar_ob)
cu.materials.append(M_LINING)

# ───────── 깔창 ─────────
def outline_poly(x0, x1, inset, n=80):
    xx = np.linspace(x0, x1, n)
    zl, zm, c = outline(xx)
    lat = [(x, zl_ - inset) for x, zl_ in zip(xx, zl)]
    med = [(x, zm_ + inset) for x, zm_ in zip(xx, zm)][::-1]
    return lat + med


bm = bmesh.new()
poly = outline_poly(7, L - 16, 3.2)
vs = [bm.verts.new((x, yb(x) + 4.2, z)) for x, z in poly]
f = bm.faces.new(vs)
bmesh.ops.triangulate(bm, faces=[f])
ins = obj_from_bm('insole', bm, [M_INSOLE])

# ───────── 다이얼 · 가이드 · 케이블 ─────────
def frame(n, t):
    z = n.normalized(); x = (t - z * t.dot(z)).normalized(); y = z.cross(x)
    m = Matrix((x, y, z)).transposed()
    return m


def add_cyl(r, depth, z0, verts, mats, bev=0.0, knurl=0.0, name='part'):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts, radius1=r, radius2=r, depth=depth)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, z0 + depth / 2))
    if knurl:
        for v in bm.verts:
            a = math.atan2(v.co.y, v.co.x)
            rr = math.hypot(v.co.x, v.co.y)
            if rr > r * 0.9:
                k = round(a / (2 * math.pi / verts))
                s = (r - knurl) / r if k % 2 else 1.0
                v.co.x *= s; v.co.y *= s
    ob = obj_from_bm(name, bm, mats)
    if bev:
        bv = ob.modifiers.new('bev', 'BEVEL'); bv.width = bev; bv.segments = 3; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(40)
    smooth(ob)
    return ob


def place(ob, p, R):
    ob.matrix_world = Matrix.Translation(p) @ R.to_4x4()


DIALS = [(0.43 * L, 0.80), (0.60 * L, 0.74)]     # (x, 각도) 바깥쪽 발등
GUIDE_TH = 1.95
parts = []
for x, th in DIALS:
    p, n, t = surf(x, th, -0.6)
    R = frame(n, t)
    for ob in [add_cyl(15.2, 3.2, 0, 64, [M_DIAL], bev=0.8, name='dial_base'),
               add_cyl(14.0, 7.0, 3.0, 72, [M_DIAL], bev=0.35, knurl=0.75, name='dial_knurl'),
               add_cyl(13.0, 1.6, 9.8, 64, [M_DIAL], bev=0.7, name='dial_cap'),
               add_cyl(5.2, 0.5, 11.2, 40, [M_DIALG], bev=0.2, name='dial_mark')]:
        place(ob, p, R); parts.append(ob)
    # 가이드 (안쪽 위) + 받침 패치
    gx = x + 9
    gp, gn, gt = surf(gx, GUIDE_TH, 0.0)
    GR = frame(gn, gt)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(15, 6.5, 2.6), verts=bm.verts); bmesh.ops.translate(bm, vec=(0, 0, 1.1), verts=bm.verts)
    g = obj_from_bm('guide', bm, [M_DIAL]); bv = g.modifiers.new('bev', 'BEVEL'); bv.width = 1.2; bv.segments = 3
    place(g, gp, GR); smooth(g); parts.append(g)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(21, 11, 0.9), verts=bm.verts); bmesh.ops.translate(bm, vec=(0, 0, 0.0), verts=bm.verts)
    g2 = obj_from_bm('guide_patch', bm, [M_TRIM]); bv = g2.modifiers.new('bev', 'BEVEL'); bv.width = 0.4; bv.segments = 2
    place(g2, gp, GR); smooth(g2); parts.append(g2)
    # 케이블 두 가닥: 가이드 양 끝 → 다이얼 옆
    dial_c = p + n * 6.0
    for e in (-1, 1):
        g_end = gp + gn * 1.4 + gt * (e * 6.5)
        towards = (g_end - dial_c); towards -= n * towards.dot(n); towards.normalize()
        d_end = dial_c + towards * 13.5 + gt * (e * 3.5)
        # 표면을 따라 (x, 각도) 보간
        pts = []
        for s in np.linspace(0, 1, 24):
            q = d_end.lerp(g_end, s)
            xx = q.x
            # 가장 가까운 각도 찾기 (단면에서)
            ths = np.linspace(0.8, 2.2, 200)
            ring = section_point(np.full_like(ths, xx), ths)
            k = np.argmin(np.linalg.norm(ring - np.array(q), axis=1))
            sp_, sn, _ = surf(xx, ths[k], 1.1)
            lift = math.sin(math.pi * s) * 0.6
            w = min(1, 4 * min(s, 1 - s))
            pts.append(q.lerp(sp_ + sn * lift, w))
        cu = bpy.data.curves.new('cable', 'CURVE'); cu.dimensions = '3D'
        sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1)
        for k2, q in enumerate(pts):
            sp.points[k2].co = (q.x, q.y, q.z, 1)
        sp.use_endpoint_u = True; sp.order_u = 4
        cu.bevel_depth = 0.5; cu.bevel_resolution = 2; cu.resolution_u = 4
        cu.materials.append(M_STEEL)
        cob = bpy.data.objects.new('cable', cu); COL.objects.link(cob); parts.append(cob)

# 랩 어퍼 겹침선 (발등 안쪽으로 비스듬히)
path = [(118, 1.62), (145, 1.76), (175, 1.93), (204, 2.13), (222, 2.42), (230, 2.75)]
pts = [surf(x, th, 0.25)[0] for x, th in path]
cu = bpy.data.curves.new('flap', 'CURVE'); cu.dimensions = '3D'
sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1)
for k, q in enumerate(pts):
    sp.points[k].co = (q.x, q.y, q.z, 1)
sp.use_endpoint_u = True; sp.order_u = 3
cu.bevel_depth = 0.55; cu.bevel_resolution = 2; cu.resolution_u = 10
cu.materials.append(M_TRIM)
fob = bpy.data.objects.new('flap', cu); COL.objects.link(fob); parts.append(fob)


# ───────── 밑창 부품: 힐 패드, 토 패드, 벤트, 클릿 ─────────
def draped_pad(poly2d, thick, mats, name, lift=0.0):
    """평면 윤곽(x, z)을 밑창 아랫면(yb)에 붙여 두께만큼 아래로"""
    bm = bmesh.new()
    top = [bm.verts.new((x, yb(x) + lift + 0.4, z)) for x, z in poly2d]
    f = bm.faces.new(top)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    nv = [g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)]
    for v in nv:
        v.co.y -= thick + 0.4
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    ob = obj_from_bm(name, bm, mats)
    bv = ob.modifiers.new('bev', 'BEVEL'); bv.width = min(1.0, thick * 0.35); bv.segments = 3; bv.limit_method = 'ANGLE'
    return ob


# 힐 패드: 물방울 모양 (뒤 둥글고 앞으로 좁아짐)
tp = []
for a in np.linspace(0, 2 * np.pi, 72, endpoint=False):
    r = 1.0
    x = 22 + 17 * math.cos(a) * (1.35 if math.cos(a) > 0 else 1.0)
    z = 15.5 * math.sin(a) * (1 - 0.32 * max(0, math.cos(a)) ** 2)
    tp.append((x, z + outline(np.array([x]))[2][0]))
parts.append(draped_pad(tp, 3.2, [M_RUBBER], 'heel_pad'))
# 토 패드: 발끝 초승달
xx = np.linspace(L - 24, L - 0.8, 30)
zl, zm, c = outline(xx)
outer = [(x, z - 1.2) for x, z in zip(xx, zl)] + [(x, z + 1.2) for x, z in zip(xx[::-1], zm[::-1])]
inner = []
for a in np.linspace(0, 1, 20):
    zz = zm[0] + 1.2 + (zl[0] - 1.2 - zm[0] - 1.2) * a
    inner.append((L - 24 + 9 * math.sin(math.pi * a), zz))
toe = outer + inner[1:-1]   # 바깥 윤곽(바깥쪽 → 끝 → 안쪽) 다음 안쪽 호(안쪽 → 바깥쪽)
parts.append(draped_pad(toe, 2.4, [M_RUBBER], 'toe_pad'))
# 엄지발가락 아래 벤트
bm = bmesh.new()
vx, vz = 0.835 * L, -22.0
vs = [bm.verts.new((vx + 9 * math.cos(a), yb(vx + 9 * math.cos(a)) - 0.12, vz + 5 * math.sin(a))) for a in np.linspace(0, 2 * np.pi, 40, endpoint=False)]
f = bm.faces.new(vs[::-1]); bmesh.ops.triangulate(bm, faces=[f])
parts.append(obj_from_bm('vent', bm, [M_VENT]))
# 3볼트 클릿: 앞이 좁은 둥근 삼각형
cx0 = 0.655 * L
cl = []
for a in np.linspace(0, 2 * np.pi, 90, endpoint=False):
    x = 33 * math.cos(a)
    w = 25 - 9 * (x / 33)       # 뒤(−x)가 넓고 앞이 좁음
    z = w * math.sin(a)
    cl.append((cx0 + x, z + outline(np.array([cx0]))[2][0]))
bm = bmesh.new()
y0 = yb(cx0)
vs = [bm.verts.new((x, y0, z)) for x, z in cl]
f = bm.faces.new(vs)
ext = bmesh.ops.extrude_face_region(bm, geom=[f])
for v in [g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)]:
    v.co.y -= 9.0
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bmesh.ops.triangulate(bm, faces=bm.faces)
cle = obj_from_bm('cleat', bm, [M_CLEAT])
bv = cle.modifiers.new('bev', 'BEVEL'); bv.width = 1.6; bv.segments = 3; bv.limit_method = 'ANGLE'
parts.append(cle)

# ───────── 메시로 굳히고 합치기 ─────────
allobs = [o for o in COL.objects]
bpy.ops.object.select_all(action='DESELECT')
for o in allobs:
    o.select_set(True)
bpy.context.view_layer.objects.active = shell
bpy.ops.object.convert(target='MESH')
for o in COL.objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = shell
bpy.ops.object.join()
R = bpy.context.view_layer.objects.active
R.name = 'QUOC_M3_Pro_R'
# 신발 좌표 → 블렌더 좌표(x, -z, y), mm → m
T = Matrix.Rotation(math.radians(90), 4, 'X') @ Matrix.Scale(0.001, 4)
R.data.transform(T)
R.matrix_world = Matrix.Identity(4)
R.data.name = 'QUOC_M3_Pro_R'
R.data.update()
# 왼발은 3D 보기에서 z를 뒤집어 만듦 (파일 크기 절반)
print('tris R', sum(len(p.vertices) - 2 for p in R.data.polygons))
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=False, export_apply=True,
                          export_image_format='JPEG', export_jpeg_quality=88, export_tangents=False,
                          export_yup=True, export_texcoords=True, export_normals=True, export_materials='EXPORT')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'quoc-m3-pro.blend'))
print('saved', OUT, os.path.getsize(OUT))
