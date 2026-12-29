"""거리장(SDF)으로 주조·단조 부품을 빚는 작은 도구. 단위 mm, 좌표 x 앞 · y 위 · z 드라이브 쪽 (three.js 와 같음)."""
import numpy as np, bpy, bmesh, openvdb
from mathutils import Matrix

class Grid:
    def __init__(s, lo, hi, h):
        s.lo, s.h = np.array(lo, float), h
        n = np.ceil((np.array(hi) - s.lo) / h).astype(int) + 1
        ax = [s.lo[i] + h * np.arange(n[i]) for i in range(3)]
        s.x, s.y, s.z = [a.astype(np.float32) for a in np.meshgrid(*ax, indexing='ij')]

def _seg(g, a, b):
    a, b = np.array(a, np.float32), np.array(b, np.float32); d = b - a; L2 = float(d @ d) or 1e-9
    t = np.clip(((g.x - a[0]) * d[0] + (g.y - a[1]) * d[1] + (g.z - a[2]) * d[2]) / L2, 0, 1)
    return np.sqrt((g.x - a[0] - t * d[0]) ** 2 + (g.y - a[1] - t * d[1]) ** 2 + (g.z - a[2] - t * d[2]) ** 2), t

def cap(g, a, b, r0, r1=None):                     # 양 끝이 둥근 막대
    d, t = _seg(g, a, b); return d - (r0 + ((r0 if r1 is None else r1) - r0) * t)
def path(g, pts, rs):                              # 여러 점을 잇는 막대
    out = None
    for i in range(len(pts) - 1):
        d = cap(g, pts[i], pts[i + 1], rs[i], rs[i + 1]); out = d if out is None else np.minimum(out, d)
    return out
def cyl(g, a, b, r, rnd=0.8):                      # 평평한 끝, 모서리만 둥근 원통
    a, b = np.array(a, np.float32), np.array(b, np.float32); d = b - a; L = float(np.linalg.norm(d)); d = d / L; c = (a + b) / 2
    px, py, pz = g.x - c[0], g.y - c[1], g.z - c[2]; h = px * d[0] + py * d[1] + pz * d[2]
    rad = np.sqrt(np.maximum(px * px + py * py + pz * pz - h * h, 0)); q0, q1 = rad - r + rnd, np.abs(h) - L / 2 + rnd
    return np.minimum(np.maximum(q0, q1), 0) + np.sqrt(np.maximum(q0, 0) ** 2 + np.maximum(q1, 0) ** 2) - rnd
def box(g, c, half, rnd=1.0, rot=None):            # 둥근 상자, rot = 3x3 (열 = 상자 축)
    px, py, pz = g.x - c[0], g.y - c[1], g.z - c[2]
    if rot is not None:
        R = np.array(rot, np.float32); px, py, pz = [px * R[0, i] + py * R[1, i] + pz * R[2, i] for i in range(3)]
    q = [np.abs(p) - hh + rnd for p, hh in zip((px, py, pz), half)]
    return np.sqrt(sum(np.maximum(k, 0) ** 2 for k in q)) + np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0) - rnd
def rotz(deg):
    a = np.radians(deg); return [[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]]
def U(a, b, k=0.0):                                # 합치기 (k = 이음부 둥글림)
    if k <= 0: return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
def UU(k, *a):
    o = a[0]
    for b in a[1:]: o = U(o, b, k)
    return o
def S(a, b, k=0.0): return -U(-a, b, k)            # 빼기
def I(a, b, k=0.0): return -U(-a, -b, k)           # 겹치는 곳

def mesh(name, g, d, tris=6000, smooth=2):
    f = openvdb.FloatGrid(1e3); f.copyFromArray(np.ascontiguousarray(d.astype(np.float32)))
    v, t, q = f.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    v = v * g.h + g.lo
    me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], [tuple(x) for x in t.tolist()] + [tuple(x) for x in q.tolist()]); me.validate()
    bm = bmesh.new(); bm.from_mesh(me)
    for _ in range(smooth): bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.4, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.triangulate(bm, faces=bm.faces); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    n = len(me.polygons)
    if n > tris:
        m = ob.modifiers.new('d', 'DECIMATE'); m.ratio = tris / n
        dg = bpy.context.evaluated_depsgraph_get(); me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); ob.modifiers.clear(); ob.data = me2; me2.name = name
    # 법선은 줄인 메시가 아니라 거리장의 기울기에서 구해 매끈하게
    me = ob.data; co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); p = (co.reshape(-1, 3) - g.lo) / g.h
    gr = np.gradient(d); i0 = np.clip(np.floor(p).astype(int), 0, np.array(d.shape) - 2); fr = p - i0; nn = np.zeros((len(p), 3))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = np.prod(np.where([dx, dy, dz], fr, 1 - fr), axis=1)[:, None]
                nn += w * np.stack([gr[c][i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz] for c in range(3)], 1)
    nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
    me.shade_smooth(); me.normals_split_custom_set_from_vertices(nn.tolist())
    print(name, n, '->', len(me.polygons)); return ob
