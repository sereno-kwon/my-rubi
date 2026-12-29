"""2단계: 라이더의 옷을 짓고 rider2.glb 로 내보냄.
blender -b -P build_rider.py -- human.blend human.glb pose.json 출력.glb
 - 몸(살) · 저지 · 빕 · 양말 · 장갑을 따로 만들고, 저지는 자전거 자세에서 천 시뮬레이션으로 주름을 잡은 뒤
   뼈 변형을 거꾸로 풀어 기본 자세에 저장. 그래서 자세 코드가 뼈를 움직이면 주름이 제자리에 생김
좌표: glTF (x 왼쪽, y 위, z 앞), 미터"""
import bpy, sys, json, struct, os, numpy as np
A = sys.argv[sys.argv.index('--') + 1:]; HUMAN, HGLB, POSE, OUT = A[:4]; SKIN = A[4]; OUT = os.path.abspath(OUT)
bpy.ops.wm.open_mainfile(filepath=HUMAN)
sc = bpy.context.scene; h = bpy.data.objects['Human']; rig = bpy.data.objects['Rig']; me = h.data
rng = np.random.default_rng(4)
# ── 뼈대 (순서는 human.glb 의 skin.joints)
raw = open(HGLB, 'rb').read(); jl = struct.unpack('<I', raw[12:16])[0]; G = json.loads(raw[20:20 + jl]); BIN0 = raw[28 + jl:]
JN = [G['nodes'][j]['name'] for j in G['skins'][0]['joints']]; JI = {n: i for i, n in enumerate(JN)}; NB = len(JN)
pz = json.load(open(POSE)); PM = np.array([np.array(pz[n]).reshape(4, 4).T for n in JN])   # 자세 행렬 (행 우선)
J = {b.name: np.array([b.head_local.x, b.head_local.z, -b.head_local.y]) for b in rig.data.bones}
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
gl = lambda c: np.stack([c[:, 0], c[:, 2], -c[:, 1]], 1)
nrm = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)

class Mesh:  # V 좌표, W 뼈 가중치(밀집), T 삼각형, TU 삼각형 uv 번호, U uv, X 추가값
    pass
def from_faces(sel, sub):
    """몸에서 면을 골라 subsurf 로 잘게 나눈 삼각형 메시"""
    m = me.copy(); o = bpy.data.objects.new('t', m); sc.collection.objects.link(o)
    for g in h.vertex_groups: o.vertex_groups.new(name=g.name)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(m); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if not sel[f.index]], context='FACES'); bm.to_mesh(m); bm.free()
    if sub: md = o.modifiers.new('s', 'SUBSURF'); md.levels = md.render_levels = sub; md.boundary_smooth = 'ALL'
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); x = e.to_mesh(); x.calc_loop_triangles()
    R = Mesh(); n = len(x.vertices); c = np.empty(n * 3); x.vertices.foreach_get('co', c); R.V = gl(c.reshape(-1, 3))
    lt = np.empty(len(x.loop_triangles) * 3, int); x.loop_triangles.foreach_get('loops', lt); lv = np.empty(len(x.loops), int); x.loops.foreach_get('vertex_index', lv)
    uv = np.empty(len(x.loops) * 2); x.uv_layers[0].data.foreach_get('uv', uv); uq, inv = np.unique(np.round(uv.reshape(-1, 2), 6), axis=0, return_inverse=True)
    R.T = lv[lt].reshape(-1, 3); R.TU = inv.reshape(-1)[lt].reshape(-1, 3); R.U = uq
    names = [g.name for g in o.vertex_groups]; R.W = np.zeros((n, NB)); R.X = {k: np.zeros(n) for k in ('scalp', 'lips')}
    for v in x.vertices:
        for g in v.groups:
            nm = names[g.group]
            if nm in JI: R.W[v.index, JI[nm]] = g.weight
            elif nm in R.X: R.X[nm][v.index] = g.weight
    R.W /= np.maximum(R.W.sum(1, keepdims=True), 1e-9); e.to_mesh_clear(); bpy.data.objects.remove(o); return R
def normals(V, T):
    f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, T[:, k], f)
    return nrm(N)
def lbs(W): return np.einsum('vb,bij->vij', W, PM)
def pose(V, W): M = lbs(W); return np.einsum('vij,vj->vi', M[:, :3, :3], V) + M[:, :3, 3]
def unpose(V, W): M = np.linalg.inv(lbs(W)); return np.einsum('vij,vj->vi', M[:, :3, :3], V) + M[:, :3, 3]
def fields(R):
    V = R.V; y = V[:, 1]; arm = [i for n, i in JI.items() if any(k in n for k in ('upperarm', 'lowerarm', 'hand', 'index', 'middle', 'ring', 'pinky', 'thumb'))]
    F = {'y': y, 'aw': R.W[:, arm].sum(1), 'x': V[:, 0], 'z': V[:, 2]}
    t = np.zeros(len(V))
    for s, l in ((1, '_l'), (-1, '_r')):
        q = V[:, 0] * s >= 0; S, E, H = J['upperarm' + l], J['lowerarm' + l], J['hand' + l]
        t1 = (V - S) @ (E - S) / ((E - S) @ (E - S)); t2 = 1 + np.maximum(0, (V - E) @ (H - E) / ((H - E) @ (H - E))); t = np.where(q, np.where(t1 <= 1, t1, t2), t)
    F['t'] = t; F['w'] = y - 0.05 * ss(-0.03, 0.10, V[:, 2]); F['c'] = y + 0.4 * V[:, 2]; F['foot'] = R.W[:, [JI[n] for n in ('foot_l', 'foot_r', 'ball_l', 'ball_r')]].sum(1)
    fin = [i for n, i in JI.items() if n[:-2].endswith(('_02', '_03')) and 'spine' not in n and 'thumb_02' not in n]; F['fin'] = R.W[:, fin].sum(1); return F
def cut(R, f, thr, mask=None):
    """값 f 의 등고선 thr 을 따라 삼각형을 자름. mask(삼각형 참/거짓)만. 새 점의 모든 값을 보간"""
    s = f > thr; k = s[R.T].sum(1); hit = (k > 0) & (k < 3)
    if mask is not None: hit &= mask
    keep = ~hit; T, TU = list(map(tuple, R.T[keep])), list(map(tuple, R.TU[keep])); tag = list(R.G[keep]) if hasattr(R, 'G') else None
    cv, cu, av, au = {}, {}, [], []
    def ev(a, b):
        q = (min(a, b), max(a, b))
        if q not in cv: t = np.clip((thr - f[q[0]]) / (f[q[1]] - f[q[0]]), 0.02, 0.98); cv[q] = (len(R.V) + len(av), t); av.append((q[0], q[1], t))
        return cv[q]
    def eu(a, b, ua, ub):
        t = ev(a, b)[1]
        if a > b: ua, ub = ub, ua
        q = (ua, ub, round(float(t), 6))
        if q not in cu: cu[q] = len(R.U) + len(au); au.append((ua, ub, t))
        return cu[q]
    for i in np.nonzero(hit)[0]:
        t, u = R.T[i], R.TU[i]; m = k[i] == 1; o = int(np.nonzero(s[t] == m)[0][0]); a, b, c = (int(t[(o + j) % 3]) for j in range(3)); ua, ub, uc = (int(u[(o + j) % 3]) for j in range(3))
        ab, ac = ev(a, b)[0], ev(a, c)[0]; uab, uac = eu(a, b, ua, ub), eu(a, c, ua, uc)
        T += [(a, ab, ac), (ab, b, c), (ab, c, ac)]; TU += [(ua, uab, uac), (uab, ub, uc), (uab, uc, uac)]
        if tag is not None: tag += [R.G[i]] * 3
    if av:
        a = np.array([x[:2] for x in av]); t = np.array([x[2] for x in av]); mx = lambda A: np.concatenate([A, A[a[:, 0]] * (1 - (t if A.ndim == 1 else t[:, None])) + A[a[:, 1]] * (t if A.ndim == 1 else t[:, None])])
        R.V = mx(R.V); R.W = mx(R.W); R.X = {q: mx(v) for q, v in R.X.items()}
        a = np.array([x[:2] for x in au]); t = np.array([x[2] for x in au]); R.U = np.concatenate([R.U, R.U[a[:, 0]] * (1 - t[:, None]) + R.U[a[:, 1]] * t[:, None]])
    R.T, R.TU = np.array(T), np.array(TU)
    if tag is not None: R.G = np.array(tag)
def keepT(R, m): R.T, R.TU = R.T[m], R.TU[m]; R.G = R.G[m] if hasattr(R, 'G') else None; R.__dict__.pop('G') if R.__dict__.get('G') is None else None
def compact(R):
    u, i = np.unique(R.T, return_inverse=True); R.T = i.reshape(-1, 3); R.V, R.W = R.V[u], R.W[u]; R.X = {k: v[u] for k, v in R.X.items()}
tri = lambda R, f: f[R.T].mean(1)
def rim(R, N, d):
    """가장자리를 안쪽으로 접어 천 두께를 만듦"""
    e = {}
    for i, t in enumerate(R.T):
        for k in range(3): e.setdefault((min(t[k], t[(k + 1) % 3]), max(t[k], t[(k + 1) % 3])), []).append((i, k))
    bd = [v[0] for v in e.values() if len(v) == 1]; vs = sorted({int(R.T[i][(k + q) % 3]) for i, k in bd for q in (0, 1)}); mp = {v: len(R.V) + j for j, v in enumerate(vs)}
    R.V = np.concatenate([R.V, R.V[vs] - N[vs] * d]); R.W = np.concatenate([R.W, R.W[vs]]); R.X = {q: np.concatenate([x, x[vs]]) for q, x in R.X.items()}; T, U, Gt = [], [], []
    for i, k in bd:
        a, b = int(R.T[i][k]), int(R.T[i][(k + 1) % 3]); ua, ub = R.TU[i][k], R.TU[i][(k + 1) % 3]
        T += [(b, a, mp[a]), (b, mp[a], mp[b])]; U += [(ub, ua, ua), (ub, ua, ub)]; Gt += [R.G[i]] * 2
    R.T = np.concatenate([R.T, T]); R.TU = np.concatenate([R.TU, U]); R.G = np.concatenate([R.G, Gt])

# ── 몸의 면을 부위별로 고름
bg = h.vertex_groups['body'].index; body = np.zeros(len(me.vertices), bool)
B0 = Mesh(); B0.V = gl(np.array([v.co[:] for v in me.vertices])); B0.W = np.zeros((len(B0.V), NB)); B0.X = {}
for v in me.vertices:
    for g in v.groups:
        n = h.vertex_groups[g.group].name
        if g.group == bg: body[v.index] = True
        elif n in JI: B0.W[v.index, JI[n]] = g.weight
B0.W /= np.maximum(B0.W.sum(1, keepdims=True), 1e-9); F0 = fields(B0)
FC = [tuple(p.vertices) for p in me.polygons]; fb = np.array([body[list(f)].all() for f in FC]); fm = lambda f, op=np.mean: np.array([op(f[list(q)]) for q in FC])
hip, knee, ank, sh, neck = J['thigh_l'][1], J['calf_l'][1], J['foot_l'][1], J['upperarm_l'][1], J['neck_01'][1]
SOCK, HEM, WAIST, COL = ank + 0.36 * (knee - ank), knee + 0.30 * (hip - knee), hip + 0.13 * (sh - hip), neck + 0.012
SLV = 0.62
y, aw, t, c, ft, fi, wy = (fm(F0[k]) for k in ('y', 'aw', 't', 'c', 'foot', 'fin', 'w')); arm = aw > 0.5; M_ = 0.07
print('Y', dict(sock=SOCK, hem=HEM, waist=WAIST, collar=COL, hip=hip, knee=knee))
parts = []   # (재질, V, N, UV, W, 색)
def emit(R, N, names, color=None, uvs=1.0):
    for gi, name in names.items():
        q = R.G == gi
        if not q.any(): continue
        pr = np.stack([R.T[q].ravel(), R.TU[q].ravel()], 1); uq, inv = np.unique(pr, axis=0, return_inverse=True)
        parts.append((name, R.V[uq[:, 0]], N[uq[:, 0]], R.U[uq[:, 1]] * uvs, R.W[uq[:, 0]], None if color is None else color[uq[:, 0]], inv.reshape(-1, 3)))

# ── 1) 살: 머리 · 목 · 팔 · 다리
S = from_faces(fb & ~(ft > 0.6) & ((arm & (t > SLV - 0.10)) | (~arm & (c > COL - 0.075)) | (~arm & (y < HEM + 0.035) & (y > SOCK - 0.05))), 0)
f = fields(S); S.G = np.zeros(len(S.T), int); N = normals(S.V, S.T)
in_ = np.maximum.reduce([f['aw'] * ss(SLV - 0.02, SLV - 0.06, f['t']), f['aw'] * ss(1.93, 1.97, f['t']) * (1 - ss(0.25, 0.6, f['fin'])) * 0.45, (1 - f['aw']) * ss(COL + 0.004, COL - 0.012, f['c']) * (f['y'] > hip), (f['y'] < hip) * ss(HEM + 0.005, HEM + 0.025, f['y']), (f['y'] < hip) * ss(SOCK - 0.005, SOCK - 0.02, f['y'])])
S.V = S.V - N * (in_ * 0.007)[:, None]
hair = np.clip(S.X['scalp'] * 1.0, 0, 1)
hairm = ss(0.15, 0.75, hair); S.V = S.V + N * (hairm * 0.0035)[:, None]
col = np.ones((len(S.V), 3)); col = col * (1 - hairm[:, None]) + np.array([0.028, 0.04, 0.062]) * hairm[:, None]
N = normals(S.V, S.T); emit(S, N, {0: 'skin'}, col)
# 눈
for g in ('helper-l-eye', 'helper-r-eye'):
    gi = h.vertex_groups[g].index; ev = [v.index for v in me.vertices if any(q.group == gi and q.weight > 0.5 for q in v.groups)]; mp = {v: i for i, v in enumerate(ev)}; V = B0.V[ev]
    T = np.array([(mp[q[0]], mp[q[i]], mp[q[i + 1]]) for q in FC if all(v in mp for v in q) for i in range(1, len(q) - 1)]); ce = V.mean(0); n = nrm(V - ce); a = n[:, 2]
    cc = np.where((a > 0.86)[:, None], [0.03, 0.02, 0.015], [0.75, 0.72, 0.68]); W = np.zeros((len(V), NB)); W[:, JI['head']] = 1; parts.append(('eye', V, n, np.zeros((len(V), 2)), W, cc, T))

# ── 2) 저지: 자전거 자세에서 천 시뮬레이션
R = from_faces(fb & ((arm & (t < SLV + 0.28)) | (~arm & (wy > WAIST - M_) & (c < COL + 0.06))), 2); compact(R)
leg = [JI[n] for n in ('thigh_l', 'thigh_r', 'calf_l', 'calf_r')]; R.W[:, JI['pelvis']] += R.W[:, leg].sum(1); R.W[:, leg] = 0; hd = JI['head']; R.W[:, JI['neck_01']] += R.W[:, hd]; R.W[:, hd] = 0
f = fields(R); N = normals(R.V, R.T); V = R.V
for _ in range(14):   # 천은 몸의 잔굴곡(배꼽, 쇄골, 가슴골)을 타지 않으므로 고르게 폄
    Ac = np.zeros_like(V); ct = np.zeros(len(V))
    for a, b in ((0, 1), (1, 2), (2, 0)): np.add.at(Ac, R.T[:, a], V[R.T[:, b]]); np.add.at(ct, R.T[:, a], 1); np.add.at(Ac, R.T[:, b], V[R.T[:, a]]); np.add.at(ct, R.T[:, b], 1)
    q = ((1 - f['aw']) * 0.6 + 0.12)[:, None]; V = V + (Ac / ct[:, None] - V) * q
out = np.einsum('ij,ij->i', R.V - V, N); V = V + N * np.maximum(out, 0)[:, None]; N = normals(V, R.T)
ease = 0.0035 + 0.0065 * (1 - f['aw']) * ss(COL, COL - 0.16, f['c']); ease = np.where(f['aw'] > 0.5, 0.0045, ease); rest = V + N * ease[:, None]
P0 = pose(rest, R.W)
def obj(name, V, T, quads=None):
    m = bpy.data.meshes.new(name); m.from_pydata(V.tolist(), [], T.tolist() if hasattr(T, 'tolist') else T); m.update(); o = bpy.data.objects.new(name, m); sc.collection.objects.link(o); return o
bi = np.nonzero(body)[0]; mp = -np.ones(len(body), int); mp[bi] = range(len(bi)); bf = [tuple(mp[list(q)]) for q, ok in zip(FC, fb) if ok]
co = obj('col', pose(B0.V[bi], B0.W[bi]), bf); cm = co.modifiers.new('c', 'COLLISION'); co.collision.thickness_outer = 0.002; co.collision.cloth_friction = 12
cl = obj('cloth', P0, R.T); cl.shape_key_add(name='Basis'); k = cl.shape_key_add(name='rest'); k.data.foreach_set('co', rest.ravel()); k.value = 0
pin = np.maximum.reduce([ss(SLV - 0.02, SLV + 0.06, f['t']) * (f['aw'] > 0.5), ss(COL - 0.03, COL, f['c']) * (f['aw'] < 0.5), ss(WAIST + 0.012, WAIST - 0.004, f['w']) * (f['aw'] < 0.5)])
vg = cl.vertex_groups.new(name='pin'); [vg.add([int(i)], float(pin[i]), 'REPLACE') for i in np.nonzero(pin > 0)[0]]
md = cl.modifiers.new('cl', 'CLOTH'); s = md.settings; s.quality = 7; s.mass = 0.16; s.tension_stiffness = s.compression_stiffness = 22; s.shear_stiffness = 8; s.bending_stiffness = 0.12; s.tension_damping = s.compression_damping = 6; s.air_damping = 1.5
s.rest_shape_key = k; s.vertex_group_mass = 'pin'; s.pin_stiffness = 1; md.collision_settings.distance_min = 0.002; md.collision_settings.collision_quality = 3; md.collision_settings.use_self_collision = False
sc.gravity = (0, -9.8, 0); FR = 36; sc.frame_start = 1; sc.frame_end = FR; md.point_cache.frame_end = FR
import time, hashlib; t0 = time.time(); CK = HUMAN + '.' + hashlib.md5(P0.round(6).tobytes() + pin.round(4).tobytes()).hexdigest()[:10] + '.npy'   # 천 계산 결과는 저장해 두고 다시 씀
if not os.path.exists(CK):
  for fr in range(1, FR + 1): sc.frame_set(fr)
  e = cl.evaluated_get(bpy.context.evaluated_depsgraph_get()); q = np.empty(len(P0) * 3); e.data.vertices.foreach_get('co', q); np.save(CK, q.reshape(-1, 3))
q = np.load(CK)
print('CLOTH', round(time.time() - t0, 1), 's verts', len(q), 'move mm', np.round(np.percentile(np.linalg.norm(q - P0, axis=1) * 1000, [50, 90, 99, 100]), 1))
ap = f['aw'] * (1 - f['aw']) * 4 * (f['y'] < J['upperarm_l'][1])   # 겨드랑이 겹침을 풂
for it in range(12):
    Ac = np.zeros_like(q); ct = np.zeros(len(q))
    for a, b in ((0, 1), (1, 2), (2, 0)): np.add.at(Ac, R.T[:, a], q[R.T[:, b]]); np.add.at(ct, R.T[:, a], 1); np.add.at(Ac, R.T[:, b], q[R.T[:, a]]); np.add.at(ct, R.T[:, b], 1)
    q = q + (Ac / ct[:, None] - q) * np.maximum(0.4 if it < 1 else 0, np.clip(ap * 1.5, 0, 0.7))[:, None]
R.V = unpose(q, R.W); print('unpose max mm', np.abs(R.V - rest).max() * 1000)
R.X['rw'], R.X['ry'], R.X['rc'], R.X['rx'], R.X['rz'], R.X['t'], R.X['aw'] = f['w'], f['y'], f['c'], q[:, 0], f['z'], f['t'], f['aw']; R.G = np.zeros(len(R.T), int)
isarm = lambda: tri(R, R.X['aw']) > 0.5
cut(R, R.X['t'], SLV, isarm()); cut(R, R.X['t'], SLV - 0.075, isarm()); cut(R, R.X['rw'], WAIST, ~isarm()); cut(R, R.X['rw'], WAIST + 0.018, ~isarm()); cut(R, R.X['rc'], COL, ~isarm()); cut(R, R.X['rc'], COL - 0.03, ~isarm())
keepT(R, np.where(isarm(), tri(R, R.X['t']) < SLV, (tri(R, R.X['rw']) > WAIST) & (tri(R, R.X['rc']) < COL)))
fr_ = lambda: tri(R, R.X['rz']) > 0.0; bk = lambda: (tri(R, R.X['rz']) < 0.0) & ~isarm()
for x in (-0.0045, 0.0045): cut(R, R.X['rx'], x, fr_() & ~isarm())
PK = WAIST + 0.165; cut(R, R.X['ry'], PK, bk()); cut(R, R.X['ry'], PK - 0.012, bk())
for x in (-0.12, -0.043, -0.040, 0.040, 0.043, 0.12): cut(R, R.X['rx'], x, bk() & (tri(R, R.X['ry']) < PK + 0.002))
a_, yy, cc, xx = isarm(), tri(R, R.X['ry']), tri(R, R.X['rc']), tri(R, R.X['rx']); g = np.zeros(len(R.T), int)
g[a_ & (tri(R, R.X['t']) > SLV - 0.075)] = 1; g[~a_ & (tri(R, R.X['rw']) < WAIST + 0.018)] = 1; g[~a_ & (cc > COL - 0.03)] = 3
pk = bk() & (yy < PK) & (np.abs(xx) < 0.12); g[pk & (yy > PK - 0.012)] = 1; g[pk & (np.abs(np.abs(xx) - 0.0415) < 0.0015)] = 1; g[fr_() & ~a_ & (np.abs(xx) < 0.0045)] = 2; R.G = g; compact(R)
N = normals(R.V, R.T); pv = np.zeros(len(R.V)); inn = (R.X['rz'] < 0) & (R.X['aw'] < 0.5) & (np.abs(R.X['rx']) <= 0.1205) & (R.X['ry'] <= PK + 1e-4)
pv[inn] = 0.0035 * ss(WAIST, WAIST + 0.02, R.X['ry'][inn]); zp = (np.abs(R.X['rx']) < 0.0046) & (R.X['rz'] > 0) & (R.X['aw'] < 0.5); pv[zp] += 0.0012
colr = ss(COL - 0.031, COL - 0.02, R.X['rc']) * (R.X['aw'] < 0.5); pv += 0.0035 * colr; R.V = R.V + N * pv[:, None]
rim(R, normals(R.V, R.T), 0.004)
def finish(R, names, uvs, color=None):
    q = pose(R.V, R.W); n = normals(q, R.T); M = np.linalg.inv(lbs(R.W)[:, :3, :3]); emit(R, nrm(np.einsum('vij,vj->vi', M, n)), names, color, uvs)
finish(R, {0: 'jersey', 1: 'trim', 2: 'zip', 3: 'jersey'}, 1.0)

# ── 3) 빕 · 양말 · 장갑: 몸에 붙는 옷
def tight(sel, sub, off, cuts, keep, groups, names, smooth=0, th=0.002, bulge=None):
    R = from_faces(sel, sub); compact(R); f = fields(R); V = R.V.copy(); N = normals(V, R.T); R.X.update(f)
    for _ in range(smooth):
        Ac = np.zeros_like(V); ct = np.zeros(len(V))
        for a, b in ((0, 1), (1, 2), (2, 0)): np.add.at(Ac, R.T[:, a], V[R.T[:, b]]); np.add.at(ct, R.T[:, a], 1); np.add.at(Ac, R.T[:, b], V[R.T[:, a]]); np.add.at(ct, R.T[:, b], 1)
        V = V + (Ac / ct[:, None] - V) * 0.5
    if smooth: V = V + N * np.maximum(np.einsum('ij,ij->i', R.V - V, N), 0)[:, None]
    R.V = V + normals(V, R.T) * (off if np.isscalar(off) else off(R)[:, None]); R.G = np.zeros(len(R.T), int)
    for q, thr in cuts: cut(R, R.X[q], thr)
    keepT(R, keep(R)); R.G = groups(R); compact(R)
    if bulge: R.V = R.V + normals(R.V, R.T) * bulge(R)[:, None]
    rim(R, normals(R.V, R.T), th); finish(R, names, 1.0)
tight(fb & ~arm & (y > HEM - 0.04) & (y < WAIST + 0.14), 1, 0.0022, [('y', HEM), ('y', HEM + 0.035), ('y', WAIST + 0.10)], lambda R: (tri(R, R.X['y']) > HEM) & (tri(R, R.X['y']) < WAIST + 0.10), lambda R: (tri(R, R.X['y']) < HEM + 0.035).astype(int), {0: 'bib', 1: 'bibhem'}, 4, 0.0025)
tight(fb & ~arm & (y < SOCK + 0.04) & (ft < 0.75), 1, lambda R: 0.0018 + 0.0012 * np.sin(np.arctan2(R.V[:, 2] - J['calf_l'][2], np.abs(R.V[:, 0]) - J['calf_l'][0]) * 1) * 0, [('y', SOCK), ('y', SOCK - 0.02), ('foot', 0.6)], lambda R: (tri(R, R.X['y']) < SOCK) & (tri(R, R.X['foot']) < 0.6), lambda R: (tri(R, R.X['y']) > SOCK - 0.02).astype(int), {0: 'sock', 1: 'sockcuff'}, 2, 0.002)
tight(fb & arm & (t > 1.7), 1, 0.0016, [('t', 1.9), ('t', 1.95), ('fin', 0.5)], lambda R: (tri(R, R.X['t']) > 1.9) & (tri(R, R.X['fin']) < 0.5), lambda R: (tri(R, R.X['t']) < 1.95).astype(int), {0: 'glove', 1: 'glovecuff'}, 1, 0.0016)

# ── GLB 쓰기 (뼈 노드는 human.glb 그대로)
B = bytearray(); acc, bv = [], []
def add(a, comp, typ, tgt=None, norm=False, mm=False):
    while len(B) % 4: B.append(0)
    d = a.tobytes(); bv.append(dict(buffer=0, byteOffset=len(B), byteLength=len(d), **({'target': tgt} if tgt else {}))); 
    if tgt == 34962 and a.ndim > 1: bv[-1]['byteStride'] = a.strides[0]
    B.extend(d); r = dict(bufferView=len(bv) - 1, componentType=comp, count=len(a), type=typ)
    if norm: r['normalized'] = True
    if mm: r['min'] = a.min(0).tolist(); r['max'] = a.max(0).tolist()
    acc.append(r); return len(acc) - 1
ib = G['accessors'][G['skins'][0]['inverseBindMatrices']]; vw = G['bufferViews'][ib['bufferView']]; ibm = np.frombuffer(BIN0, '<f4', NB * 16, vw.get('byteOffset', 0) + ib.get('byteOffset', 0)).reshape(NB, 16)
G['skins'][0]['inverseBindMatrices'] = add(ibm, 5126, 'MAT4'); mats, prims, tot = [], [], 0
for name, V, N, U, W, C, T in parts:
    top = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, top, 1); w /= w.sum(1, keepdims=True); wi = np.round(w * 255).astype(int); wi[:, 0] += 255 - wi.sum(1); top = np.where(wi > 0, top, 0)
    at = dict(POSITION=add(V.astype('<f4'), 5126, 'VEC3', 34962, mm=True), NORMAL=add(np.concatenate([np.round(N * 127), np.zeros((len(N), 1))], 1).astype('i1'), 5120, 'VEC3', 34962, True), JOINTS_0=add(top.astype('u1'), 5121, 'VEC4', 34962), WEIGHTS_0=add(wi.astype('u1'), 5121, 'VEC4', 34962, True))
    if name != 'eye': at['TEXCOORD_0'] = add(np.stack([U[:, 0], 1 - U[:, 1]], 1).astype('<f4'), 5126, 'VEC2', 34962)
    if C is not None: at['COLOR_0'] = add(np.concatenate([np.round(np.clip(C, 0, 1) * 255), np.full((len(C), 1), 255)], 1).astype('u1'), 5121, 'VEC4', 34962, True)
    if name not in mats: mats.append(name)
    ix = T.ravel(); prims.append(dict(attributes=at, indices=add(ix.astype('<u2' if len(V) < 65535 else '<u4'), 5123 if len(V) < 65535 else 5125, 'SCALAR', 34963), material=mats.index(name))); tot += len(T); print(f'{name:10s} {len(V):6d} v {len(T):6d} t')
im = bpy.data.images.load(SKIN); n = im.size[0]; px = np.empty(n * n * 4, 'f4'); im.pixels.foreach_get(px); px = px.reshape(n, n, 4)[::-1].copy(); yy_, xx_ = np.mgrid[0:n, 0:n] / n
m = ss(0.46, 0.58, yy_) * ss(0.88, 0.85, yy_) * ss(0.65, 0.64, xx_); arm_ = px[int(.14 * n):int(.2 * n), int(.03 * n):int(.1 * n), :3].mean((0, 1)); leg_ = px[int(.62 * n):int(.8 * n), int(.15 * n):int(.24 * n), :3].mean((0, 1)); lg = px[..., :3]
fx = arm_ * 0.97 + (lg - leg_) * 0.62; px[..., :3] = np.clip(lg * (1 - m[..., None]) + fx * m[..., None], 0, 1); im.pixels.foreach_set(px[::-1].ravel()); im.update(); im.file_format = 'JPEG'; im.filepath_raw = OUT + '.jpg'; im.save(filepath=OUT + '.jpg', quality=88)
img = open(OUT + '.jpg', 'rb').read(); os.remove(OUT + '.jpg')
while len(B) % 4: B.append(0)
bv.append(dict(buffer=0, byteOffset=len(B), byteLength=len(img))); B.extend(img)
while len(B) % 4: B.append(0)
G['materials'] = [dict(name=n, pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=0.6, **({'baseColorTexture': {'index': 0}} if n == 'skin' else {}))) for n in mats]
G['images'] = [dict(bufferView=len(bv) - 1, mimeType='image/jpeg')]; G['samplers'] = [dict(magFilter=9729, minFilter=9987)]; G['textures'] = [dict(source=0, sampler=0)]
G['meshes'] = [dict(name='Rider', primitives=prims)]; G['accessors'] = acc; G['bufferViews'] = bv; G['buffers'] = [dict(byteLength=len(B))]; G['extensionsUsed'] = G['extensionsRequired'] = ['KHR_mesh_quantization']
js = json.dumps(G, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
open(OUT, 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(B)) + struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(B), b'BIN\0') + B); print('OUT', tot, 'tris', os.path.getsize(OUT) // 1024, 'KB')
