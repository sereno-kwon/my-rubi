# 블렌더(bpy)로 Partington R-Series MKII · Scope Artech 휠을 만들어 GLB로 내보냄 (타이어 제외: 3D 보기에서 타이어 폭에 맞춰 그림)
# 실행: python3 build_wheels.py --set sc-4 --out ../../wheel-sc-4.glb   (세트: pt-3944, pt-31, sc-2, sc-4, sc-6, all)
# 좌표: 휠 좌표(mm) x·y = 바퀴 면, z = 액슬(+z = 드라이브 쪽, 로터는 -z). 마지막에 블렌더 좌표(x, -z, y)와 미터로 바꿈
#  → GLB 안에서는 x·y = 바퀴 면, z = 액슬 (3D 보기의 바퀴 그룹과 같은 축)
import math
import os
import sys
import numpy as np
import bpy
import bmesh
from mathutils import Matrix
from scipy.interpolate import PchipInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
TAU = 2 * math.pi
BSD_R = 311.0        # 622 / 2
HOOK_R = 313.0       # 훅 꼭대기 (3D 보기 타이어 안쪽 반경과 맞춤)

SETS = {
    # fd/rd 림 높이, W 바깥 폭, fs/rs 스포크 수, 허브 플랜지 z (앞, 뒤), 허브 반경
    'pt-3944': dict(brand='pt', fd=39, rd=44, W=26.5, fs=20, rs=20),
    'pt-31': dict(brand='pt', fd=31, rd=31, W=26.5, fs=20, rs=20),
    'sc-2': dict(brand='sc', fd=22, rd=22, W=31.0, fs=18, rs=24),
    'sc-4': dict(brand='sc', fd=45, rd=45, W=31.0, fs=18, rs=24),
    'sc-6': dict(brand='sc', fd=65, rd=65, W=31.0, fs=18, rs=24),
}
FL = {False: (-34.0, 34.0), True: (-36.0, 20.0)}     # 앞 / 뒤 플랜지 z (3D 보기 기존 값과 같음)
HUB_HALF = {False: 47.0, True: 62.0}                 # 로드 디스크 프레임 기준 (앞 SPEC.frontZ 50 - 3, 뒤 dropZ 65 - 3)
HUB_R = 20.0

# ───────── 공통 ─────────
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, rough, metal=0.0, coat=0.0, normal_img=None, normal_strength=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if coat:
        b.inputs['Coat Weight'].default_value = coat
        b.inputs['Coat Roughness'].default_value = 0.1
    if normal_img:
        im = bpy.data.images.load(normal_img)
        im.colorspace_settings.name = 'Non-Color'
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = im; tn.extension = 'REPEAT'
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = normal_strength
        nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    return m


def new_obj(name, verts, faces, mats, face_mat=None, uvs=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    for m in mats:
        me.materials.append(m)
    if face_mat is not None:
        me.polygons.foreach_set('material_index', list(face_mat))
    if uvs is not None:
        uvl = me.uv_layers.new(name='UVMap')
        uvl.data.foreach_set('uv', np.asarray(uvs, np.float32).ravel())
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def lathe(name, prof, seg, mats, prof_mat=None, u_rep=1.0, v_len=None, closed=True):
    """prof: [(r, z), ...] 닫힌 단면. 면마다 루프 UV (u = 둘레 * u_rep, v = 단면 길이 / v_len)"""
    prof = np.asarray(prof, float)
    n = len(prof)
    a = np.linspace(0, TAU, seg, endpoint=False)
    verts = []
    for ai in a:
        for r, z in prof:
            verts.append((r * math.cos(ai), r * math.sin(ai), z))
    seglen = np.linalg.norm(np.diff(np.vstack([prof, prof[:1]]), axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seglen)])
    faces, fm, uvs = [], [], []
    m_cnt = n if closed else n - 1
    for i in range(seg):
        i2 = (i + 1) % seg
        for j in range(m_cnt):
            j2 = (j + 1) % n
            faces.append((i * n + j, i2 * n + j, i2 * n + j2, i * n + j2))
            fm.append(prof_mat[j] if prof_mat is not None else 0)
            u0, u1 = i / seg * u_rep, (i + 1) / seg * u_rep
            v0 = cum[j] / (v_len or cum[-1]); v1 = cum[j + 1] / (v_len or cum[-1])
            uvs += [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    return new_obj(name, verts, faces, mats, fm, uvs)


def frames_along(pts):
    """평행 이동 프레임 (접선, 법선, 종법선)"""
    pts = np.asarray(pts, float)
    t = np.gradient(pts, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    ref = np.array([0, 0, 1.0]) if abs(t[0][2]) < 0.9 else np.array([1.0, 0, 0])
    n0 = np.cross(t[0], ref); n0 /= np.linalg.norm(n0)
    ns = [n0]
    for k in range(1, len(pts)):
        v = ns[-1] - t[k] * np.dot(ns[-1], t[k])
        v /= np.linalg.norm(v)
        ns.append(v)
    ns = np.array(ns)
    bs = np.cross(t, ns)
    return t, ns, bs


def sweep(name, pts, rad_a, rad_b, mats, sides=10, orient=None, cap=True):
    """pts 를 따라 타원 단면 튜브. rad_a/rad_b: 점마다 반지름 (a = orient 방향)"""
    pts = np.asarray(pts, float)
    t, ns, bs = frames_along(pts)
    if orient is not None:          # orient: 점마다 단면 넓은 쪽 방향
        o = np.asarray(orient, float)
        o = o - t * (o * t).sum(1, keepdims=True)
        o /= np.linalg.norm(o, axis=1, keepdims=True)
        ns, bs = o, np.cross(t, o)
    verts, faces = [], []
    m = len(pts)
    for k in range(m):
        for s in range(sides):
            ang = s / sides * TAU
            verts.append(pts[k] + ns[k] * rad_a[k] * math.cos(ang) + bs[k] * rad_b[k] * math.sin(ang))
    for k in range(m - 1):
        for s in range(sides):
            s2 = (s + 1) % sides
            faces.append((k * sides + s, k * sides + s2, (k + 1) * sides + s2, (k + 1) * sides + s))
    if cap:
        c0 = len(verts); verts.append(pts[0]); c1 = len(verts); verts.append(pts[-1])
        for s in range(sides):
            s2 = (s + 1) % sides
            faces.append((c0, s2, s))
            faces.append((c1, (m - 1) * sides + s, (m - 1) * sides + s2))
    return new_obj(name, verts, faces, mats)


def join(obs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name; o.data.name = name
    return o


# ───────── 림 단면 ─────────
def rim_profile(d, W, brand):
    """훅 꼭대기(바깥쪽)부터 옆면을 따라 안쪽 끝까지, 반대 옆면으로 올라와 타이어 시트로 닫는 단면.
    반환: 점 목록, 점마다 재질 구간 (0 옆면, 1 코·비드)"""
    hw = W / 2
    r0 = BSD_R - d
    # 옆면 폭 비율 f(t), t = 0 (훅 아래) → 1 (안쪽 끝)
    if brand == 'pt':
        tk, fk = [0, 0.1, 0.3, 0.5, 0.68, 0.8], [0.93, 0.985, 1.0, 0.975, 0.9, 0.8]
        tc = 0.8
    else:
        tk, fk = [0, 0.1, 0.28, 0.46, 0.64, 0.78], [0.9, 0.975, 1.0, 0.985, 0.93, 0.84]
        tc = 0.78
    f = PchipInterpolator(tk, fk)
    side = []
    n_side = 18
    for i in range(n_side + 1):
        t = i / n_side * tc
        side.append((HOOK_R - 1.5 - (HOOK_R - 1.5 - r0) * t, hw * float(f(t))))
    # 안쪽 끝: 타원 캡
    f_c = float(f(tc)) * hw
    r_c = HOOK_R - 1.5 - (HOOK_R - 1.5 - r0) * tc
    for i in range(1, 9):
        ang = i / 8 * (math.pi / 2)
        side.append((r_c - (r_c - r0) * math.sin(ang), f_c * math.cos(ang)))
    # side 는 +z 쪽 반단면 (훅 아래 → 안쪽 끝 z=0)
    right = side                          # +z
    left = [(r, -z) for r, z in side[::-1]][1:]   # 안쪽 끝 → -z 훅 아래
    # 훅·비드 시트 (타이어 안쪽이라 거의 안 보임)
    top = [(HOOK_R - 0.3, -hw * 0.9), (HOOK_R, -hw * 0.82), (HOOK_R - 1.2, -hw * 0.68), (BSD_R - 1.2, -hw * 0.66),
           (BSD_R - 3.5, -hw * 0.3), (BSD_R - 3.5, hw * 0.3), (BSD_R - 1.2, hw * 0.66), (HOOK_R - 1.2, hw * 0.68),
           (HOOK_R, hw * 0.82), (HOOK_R - 0.3, hw * 0.9)]
    # 순서: -z 훅 꼭대기 → 비드 시트 → +z 훅 꼭대기 → +z 옆면 아래로 → 안쪽 끝 → -z 옆면 위로
    prof = top + right + left
    zone = [1] * len(top)
    for r, z in right + left:
        t = (HOOK_R - 1.5 - r) / (HOOK_R - 1.5 - r0)
        zone.append(0 if 0.06 < t < 0.9 else 1)
    return prof, zone


# ───────── 스포크 배열 (3D 보기의 기존 배열과 같은 규칙) ─────────
def lacing(brand, N, rear, r_rim):
    fl = FL[rear]
    hp = lambda a, side: np.array([HUB_R * math.cos(a), HUB_R * math.sin(a), fl[1] if side > 0 else fl[0]])
    rp = lambda a, side: np.array([r_rim * math.cos(a), r_rim * math.sin(a), side * 3.0])
    out = []      # pt: (허브 꼭짓점, 림1, 림2, side) / sc: (허브점, 림점, side)
    if brand == 'pt':
        for p in range(N // 2):
            side = 1 if p % 2 else -1
            a = p / (N / 2) * TAU
            out.append((a, hp(a, side), rp(a - 1.42, side), rp(a + 1.42, side), side))
    else:
        nA = N // 3; nB = N - nA; sideA = -1 if rear else 1
        for i in range(nA):
            a = i / nA * TAU
            out.append((hp(a, sideA), rp(a + ((1 if i % 2 else -1) * TAU / nA * 0.5 if rear else 0), sideA), sideA))
        for j in range(nB):
            ld = 1 if j % 2 else -1
            a = (j // 2 + 0.5) / (nB / 2) * TAU + ld * 0.14
            out.append((hp(a, -sideA), rp(a + ld * TAU / nB * 2.2, -sideA), -sideA))
    return out


# ───────── 비늘(에어로스케일) 노멀 타일 ─────────
def scale_tile(path, Ws=13.0, Hr=9.5, px=256):
    """가로 = 비늘 1개 폭(Ws mm), 세로 = 비늘 2줄(2·Hr mm). 비늘 끝(둥근 쪽)이 +v(타이어 쪽)를 향함"""
    from PIL import Image
    H = int(px * 2 * Hr / Ws)
    x = (np.arange(px) + 0.5) / px * Ws
    y = (np.arange(H) + 0.5) / H * 2 * Hr
    X, Y = np.meshgrid(x, y)
    R = Ws * 0.62
    h = np.full(X.shape, -1.0)
    owner = np.full(X.shape, -1e9)
    # 아래 줄부터 덮어씀: 위(큰 v)에 있는 비늘이 아래 비늘을 덮음
    for row in range(-2, 4):
        cy = row * Hr
        off = (row % 2) * Ws / 2
        for col in range(-1, 3):
            cx = col * Ws + off
            dx, dy = X - cx, Y - cy
            dist = np.hypot(dx, dy)
            inside = (dist < R) & (dy > -Hr * 0.2)
            hh = 0.55 * (dist / R) ** 1.4 + 0.08 * (dy / R)
            upd = inside & (cy >= owner)
            h = np.where(upd, hh, h)
            owner = np.where(upd, cy, owner)
    h = np.where(h < 0, 0, h)
    # 부드럽게 (단차 경계 살짝)
    from scipy.ndimage import gaussian_filter
    h = gaussian_filter(h, 1.2, mode='wrap')
    dx_mm = Ws / px; dy_mm = 2 * Hr / H
    gx = np.gradient(h, axis=1) / dx_mm
    gy = np.gradient(h, axis=0) / dy_mm
    # three.js 는 탄젠트 없이 UV 미분으로 노멀맵을 풀어 v 성분이 (Ws / 타일 높이) 배로 줄어듦: 미리 보정
    n = np.stack([-gx, -gy * (2 * Hr / Ws), np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    img = ((n * 0.5 + 0.5) * 255).round().astype(np.uint8)
    Image.fromarray(np.flipud(img)).save(path)
    return Ws, 2 * Hr


# ───────── 허브 ─────────
def hub_pt(rear, mats):
    """Partington: 모래시계 모양 카본 센터 셸 + 채널 플랜지(블랙) + 엔드캡, 뒤는 은색 프리허브"""
    M_SHELL, M_FL, M_SIL = mats
    fl = FL[rear]; hh = HUB_HALF[rear]
    obs = []
    zl, zr = fl
    # 센터 셸: 플랜지 사이 모래시계
    zs = np.linspace(zl + 2.5, zr - 2.5, 24)
    zm = (zl + zr) / 2; half = (zr - zl) / 2 - 2.5
    prof = [(9.0, zs[0])] + [(11.5 + 6.5 * ((z - zm) / half) ** 2, z) for z in zs] + [(9.0, zs[-1])]
    obs.append(lathe('hub_shell', prof, 64, [M_SHELL]))
    # 플랜지 (가운데 홈이 있는 원판)
    for z in fl:
        p = [(9, z - 3), (HUB_R + 1.6, z - 3), (HUB_R + 2.2, z - 2.2), (HUB_R + 2.2, z - 1.1), (HUB_R - 0.6, z - 0.7),
             (HUB_R - 0.6, z + 0.7), (HUB_R + 2.2, z + 1.1), (HUB_R + 2.2, z + 2.2), (HUB_R + 1.6, z + 3), (9, z + 3)]
        obs.append(lathe('hub_flange', p, 72, [M_FL]))
    # 왼쪽 끝: 센터락 + 엔드캡
    p = [(6.5, zl - 3), (13.5, zl - 3), (13.5, zl - 9), (16.5, zl - 9.5), (16.5, zl - 13.5), (12, zl - 14), (11, -hh + 1), (10, -hh), (6.5, -hh)]
    obs.append(lathe('hub_left', p, 48, [M_FL], closed=True))
    if rear:
        # 프리허브 (은색, 스플라인 홈은 다각형으로)
        p = [(6.5, zr + 3), (14, zr + 3), (17.2, zr + 5), (17.2, hh - 6), (15, hh - 5), (15, hh - 3), (11, hh - 1.5), (10, hh), (6.5, hh)]
        obs.append(lathe('freehub', p, 64, [M_SIL]))
    else:
        p = [(6.5, zr + 3), (13, zr + 3), (13, zr + 8), (11, hh - 1), (10, hh), (6.5, hh)]
        obs.append(lathe('hub_right', p, 48, [M_FL]))
    return obs


def hub_sc(rear, mats, spokes):
    """Scope: 3D 프린팅 허브. 가는 바디 튜브 + 스포크마다 뼈대 같은 암(플랜지), 암 사이 얇은 웹"""
    M_HUB, M_RING = mats
    fl = FL[rear]; hh = HUB_HALF[rear]
    obs = []
    zl, zr = fl
    prof = [(8.5, zl - 2)] + [(10.5 + 2.2 * ((z - (zl + zr) / 2) / ((zr - zl) / 2)) ** 4, z) for z in np.linspace(zl, zr, 20)] + [(8.5, zr + 2)]
    obs.append(lathe('hub_body', prof, 48, [M_HUB]))
    # 플랜지 링 (암 뿌리)
    for z in fl:
        p = [(9, z - 2.4), (14, z - 2.4), (15, z - 1.2), (15, z + 1.2), (14, z + 2.4), (9, z + 2.4)]
        obs.append(lathe('hub_root', p, 48, [M_HUB]))
    # 암: 스포크 머리 자리(허브점)까지 휘어진 뼈대, 머리 자리에는 작은 고리
    for hpnt, rim, side in spokes:
        a = math.atan2(hpnt[1], hpnt[0])
        z = hpnt[2]
        root = np.array([14 * math.cos(a), 14 * math.sin(a), z - side * 3.0])
        tip = np.array([hpnt[0], hpnt[1], z])
        mid = (root + tip) / 2 + np.array([0, 0, -side * 1.2])
        pts = [root, mid, tip]
        pts = [root + (tip - root) * s + np.array([0, 0, -side * 1.6 * math.sin(math.pi * s)]) for s in np.linspace(0, 1, 7)]
        ra = [2.6 - 1.0 * s for s in np.linspace(0, 1, 7)]
        rb = [1.9 - 0.5 * s for s in np.linspace(0, 1, 7)]
        obs.append(sweep('hub_arm', pts, ra, rb, [M_HUB], sides=8))
        # 스포크 머리 고리
        dirv = rim - tip; dirv /= np.linalg.norm(dirv)
        pts = [tip - dirv * 1.6, tip + dirv * 1.6]
        obs.append(sweep('hub_eye', pts, [2.5, 2.5], [2.5, 2.5], [M_HUB], sides=12))
    # 웹: 같은 플랜지의 이웃 팁을 잇는 가는 호
    for side in (-1, 1):
        tips = sorted([h for h, r, s in spokes if s == side], key=lambda p: math.atan2(p[1], p[0]))
        for k in range(len(tips)):
            p0, p1 = tips[k], tips[(k + 1) % len(tips)]
            a0, a1 = math.atan2(p0[1], p0[0]), math.atan2(p1[1], p1[0])
            if a1 <= a0:
                a1 += TAU
            pts = [np.array([(HUB_R - 4.5 - 2.5 * math.sin(math.pi * s)) * math.cos(a0 + (a1 - a0) * s),
                             (HUB_R - 4.5 - 2.5 * math.sin(math.pi * s)) * math.sin(a0 + (a1 - a0) * s), p0[2] - side * 0.6]) for s in np.linspace(0, 1, 8)]
            obs.append(sweep('hub_web', pts, [0.9] * 8, [1.4] * 8, [M_HUB], sides=6))
    # 왼쪽 끝 센터락, 오른쪽 끝 (뒤는 라쳇 링과 프리허브)
    p = [(6.5, zl - 2), (12, zl - 2), (12, zl - 7), (16, zl - 7.5), (16, zl - 11.5), (11.5, zl - 12), (10.5, -hh + 1), (9.5, -hh), (6.5, -hh)]
    obs.append(lathe('hub_left', p, 48, [M_RING]))
    if rear:
        p = [(6.5, zr + 2), (19.5, zr + 2.5), (20, zr + 5), (19.5, zr + 7.5), (16.5, zr + 8), (16.5, hh - 5), (14, hh - 4), (11, hh - 1.5), (10, hh), (6.5, hh)]
        ring = lathe('freehub', p, 36, [M_RING])
        obs.append(ring)
    else:
        p = [(6.5, zr + 2), (12, zr + 2), (12, zr + 8), (10.5, hh - 1), (9.5, hh), (6.5, hh)]
        obs.append(lathe('hub_right', p, 48, [M_RING]))
    return obs


# ───────── 스포크 ─────────
def spokes_pt(items, M_SP):
    obs = []
    for a, apex, r1, r2, side in items:
        # 꼭짓점에서 플랜지 홈을 감아 도는 작은 U (반경 3 mm 필렛)
        d1 = r1 - apex; d1 /= np.linalg.norm(d1)
        d2 = r2 - apex; d2 /= np.linalg.norm(d2)
        inward = -np.array([math.cos(a), math.sin(a), 0])
        loop = apex + inward * 1.8
        # 다리는 곧게, 꼭짓점만 이차 베지어로 둥글게 감음
        e1, e2 = apex + d1 * 6.0, apex + d2 * 6.0
        leg1 = [r1 + (e1 - r1) * t for t in np.linspace(0, 1, 8)]
        arc = [(1 - t) ** 2 * e1 + 2 * (1 - t) * t * loop + t ** 2 * e2 for t in np.linspace(0, 1, 9)[1:-1]]
        leg2 = [e2 + (r2 - e2) * t for t in np.linspace(0, 1, 8)]
        Q = np.array(leg1 + arc + leg2)
        r = [1.15] * len(Q)
        obs.append(sweep('spoke', Q, r, [0.95] * len(Q), [M_SP], sides=10))
    return obs


def spokes_sc(items, M_SP):
    """Carbonlite 에어로 스포크: 가운데 4.0 x 1.3 mm 납작, 양 끝 둥근 2 mm"""
    obs = []
    for hpnt, rim, side in items:
        s = np.concatenate([[0, 0.02, 0.05, 0.08], np.linspace(0.12, 0.9, 6), [0.94, 0.97, 1.0]])
        P = hpnt[None, :] + (rim - hpnt)[None, :] * s[:, None]
        flat = np.clip(np.minimum((s - 0.05) / 0.07, (0.96 - s) / 0.06), 0, 1)
        ra = 1.0 + 1.0 * flat          # 넓은 쪽 반지름 1 → 2
        rb = 1.0 - 0.35 * flat         # 얇은 쪽 1 → 0.65
        dirv = (rim - hpnt) / np.linalg.norm(rim - hpnt)
        wide = np.cross(dirv, [0, 0, 1.0]); wide /= np.linalg.norm(wide)
        obs.append(sweep('spoke', P, ra, rb, [M_SP], sides=12, orient=[wide] * len(P)))
        # 허브 쪽 머리
        obs.append(sweep('spoke_head', [hpnt - dirv * 2.2, hpnt - dirv * 0.8], [1.7, 1.7], [1.7, 1.7], [M_SP], sides=10))
    return obs


# ───────── 바퀴 하나 ─────────
def build_wheel(key, rear):
    S = SETS[key]
    brand, d, W = S['brand'], (S['rd'] if rear else S['fd']), S['W']
    N = S['rs'] if rear else S['fs']
    prof, zone = rim_profile(d, W, brand)
    r0 = BSD_R - d
    obs = []
    if brand == 'pt':
        M_RIM = mat('PT_rim', (0.085, 0.088, 0.092), 0.55, coat=0.15)
        M_SP = mat('PT_spoke', (0.10, 0.10, 0.105), 0.45)
        rim = lathe('rim', prof, 200, [M_RIM])
        obs.append(rim)
        items = lacing('pt', N, rear, r0 + 2.5)
        obs += spokes_pt(items, M_SP)
        obs += hub_pt(rear, [mat('PT_hub_shell', (0.012, 0.012, 0.014), 0.14, coat=1.0),
                             mat('PT_hub_alloy', (0.02, 0.02, 0.022), 0.38, metal=0.7),
                             mat('PT_freehub', (0.72, 0.72, 0.72), 0.24, metal=1.0)])
    else:
        Ws, Ht = scale_tile(os.path.join(HERE, 'sc_scales.png'))
        circ = TAU * (BSD_R - d * 0.45)
        u_rep = max(1, round(circ / Ws))
        M_RIM = mat('SC_rim_scales', (0.05, 0.052, 0.055), 0.42, coat=0.2, normal_img=os.path.join(HERE, 'sc_scales.png'))
        M_RIM2 = mat('SC_rim', (0.05, 0.052, 0.055), 0.38, coat=0.25)
        rim = lathe('rim', prof, 200, [M_RIM, M_RIM2], prof_mat=zone, u_rep=u_rep, v_len=Ht)
        obs.append(rim)
        items = lacing('sc', N, rear, r0 + 2.5)
        obs += spokes_sc(items, mat('SC_spoke', (0.30, 0.30, 0.31), 0.36, metal=0.25))
        obs += hub_sc(rear, [mat('SC_hub', (0.045, 0.045, 0.048), 0.5, metal=0.55), mat('SC_ring', (0.03, 0.03, 0.032), 0.4, metal=0.7)], items)
    o = join(obs, ('rear' if rear else 'front'))
    T = Matrix.Rotation(math.radians(90), 4, 'X') @ Matrix.Scale(0.001, 4)
    o.data.transform(T)
    o.matrix_world = Matrix.Identity(4)
    return o


def build_set(key, out):
    reset()
    build_wheel(key, False)
    build_wheel(key, True)
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=False, export_apply=True,
                              export_image_format='AUTO', export_tangents=False, export_yup=True,
                              export_texcoords=True, export_normals=True, export_materials='EXPORT')
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, f'wheel-{key}.blend'))
    print('saved', out, os.path.getsize(out))


if __name__ == '__main__':
    key = sys.argv[sys.argv.index('--set') + 1] if '--set' in sys.argv else 'sc-4'
    outdir = sys.argv[sys.argv.index('--outdir') + 1] if '--outdir' in sys.argv else HERE
    keys = list(SETS) if key == 'all' else [key]
    for k in keys:
        build_set(k, os.path.join(outdir, f'wheel-{k}.glb'))
