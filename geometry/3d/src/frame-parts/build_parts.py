"""3D 보기의 프레임·조종부 부품(../../parts.glb)을 만드는 블렌더 스크립트.
  blender -b -P build_parts.py -- [--out ../../parts.glb]
튜브는 3D 보기 코드가 지오메트리 수치로 그리고, 여기서는 크기가 변하지 않는 주조·단조 부품만 만든다."""
import sys, os, math, numpy as np, bpy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from sdf import *
arg = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = arg[arg.index('--out') + 1] if '--out' in arg else os.path.join(HERE, '..', '..', 'parts.glb')
bpy.ops.wm.read_factory_settings(use_empty=True)
H = 0.7

# 1. 포크 크라운 (봄보라: 위 팔과 아래 아치 사이가 뚫린 주조 크라운). 원점 = 크라운 레이스, +y = 스티어러 위쪽, 블레이드 중심 z = ±46
def crown():
    g = Grid((-26, -78, -66), (26, 8, 66), H); BZ = 46
    d = cyl(g, (0, 1, 0), (0, -25, 0), 18.5, 1.5)
    for s in (-1, 1):
        d = U(d, cap(g, (0, -8, s * 10), (0, -12, s * (BZ - 4)), 6.5, 6.5), 3)
        d = U(d, box(g, (0, -11.5, s * 28), (11, 5.2, 20), 4), 3)
        sock = I(cap(g, (0, -14, s * BZ), (0, -80, s * BZ), 14.6), -(g.y + 58 - 0.9 * np.abs(g.x)), 2)       # 아래가 뾰족하게 내려오는 소켓
        sock = I(sock, g.y + 6 + 0.25 * (np.abs(g.z) - BZ), 3)
        d = U(d, sock, 4)
        arc = [(0, -28 - 34 * (1 - math.cos(t)) * 0.95, s * (BZ - 11) * math.sin(t)) for t in np.linspace(0, math.pi / 2, 9)]
        for i in range(8): d = U(d, box_seg(g, arc[i], arc[i + 1], 12, 4.2), 2.5)
    d = S(d, cyl(g, (30, -14, 0), (-30, -14, 0), 3, .1), .6)
    for s in (-1, 1): d = S(d, cyl(g, (0, -35, s * 48), (0, -35, s * 70), 2.6, .1), .6)
    return mesh('crown', g, d, 9000)
def box_seg(g, a, b, hx, r):                       # x 방향으로 납작하게 넓은 띠
    d, t = None, None
    gg = type('G', (), {})(); gg.x = np.sign(g.x) * np.maximum(np.abs(g.x) - (hx - r), 0); gg.y, gg.z = g.y, g.z
    return cap(gg, a, b, r)

# 2. 뒤 드롭아웃 (12 mm 스루액슬). 원점 = 액슬 중심, 바깥쪽이 +z (왼쪽은 z 를 뒤집어 씀). 체인스테이는 -8 도, 시트스테이는 58 도 방향
CS, SS = math.radians(-8), math.radians(56)
def drop(name, left):
    g = Grid((-30, -26, -14), (62, 58, 14), .55)
    c, s = np.array([math.cos(CS), math.sin(CS), 0]), np.array([math.cos(SS), math.sin(SS), 0])
    d = cyl(g, (0, 0, -6), (0, 0, 6), 14.5, 1.4)
    d = U(d, cap(g, c * 6, c * 46, 9.5, 8.2), 7); d = U(d, cap(g, s * 6, s * 46, 8.5, 6.6), 7)
    d = U(d, box(g, (15, 7, 0), (10, 9, 3.2), 2.5), 9)
    d = U(d, cap(g, (-10, 2, 0), (-20, 4, 0), 4.6), 4); d = U(d, cyl(g, (-20, 4, -3.6), (-20, 4, 3.6), 5.4, .8), 1.5)
    d = S(d, cyl(g, (-20, 4, -9), (-20, 4, 9), 2.6, .1), .5)
    d = S(d, cyl(g, (0, 0, -20), (0, 0, 20), 6.4, .1), .7)
    if not left:
        d = S(d, box(g, (2, -4, 12), (40, 40, 6.6), .4) if False else cyl(g, (0, 0, 4.2), (0, 0, 20), 11.5, .3), .5)
    return mesh(name, g, d, 5200)

# 3. 행어 (검은 아노다이징, 볼트 두 개로 드라이브 쪽 바깥에 붙음)
def hanger():
    g = Grid((-28, -44, -6), (30, 26, 12), .5)
    d = cyl(g, (0, 0, -2.5), (0, 0, 2.5), 11, .8)
    for a, b, r0, r1 in [((0, 0, 0), (15, -9, 0), 9, 7), ((0, 0, 0), (7, 15, 0), 9, 6.6), ((0, 0, 0), (-9, -28, 0), 8, 6.5)]:
        x = cap(g, a, b, r0, r1); d = U(d, I(x, np.abs(g.z) - 2.5, .8), 4)
    d = U(d, cyl(g, (-9, -28, -3.6), (-9, -28, 3.6), 9, .8), 2); d = S(d, cyl(g, (-9, -28, -9), (-9, -28, 9), 4.8, .1), .5)
    d = S(d, cyl(g, (0, 0, .5), (0, 0, 9), 6.4, .1), .4)
    for p in ((15, -9), (7, 15)): d = U(d, S(cyl(g, (*p, 1), (*p, 4.6), 3.9, .6), cyl(g, (*p, 3), (*p, 9), 2, .1), .2), .2)
    return mesh('hanger', g, d, 3000)

# 4. 앞 포크 끝 (12 mm 스루액슬 + 펜더·랙 아일렛 2개). 원점 = 액슬, 바깥 +z. 블레이드는 뒤쪽 위 (118 도) 에서 내려옴
BL = math.radians(118)
def tip():
    g = Grid((-42, -20, -14), (24, 52, 14), .5); s = np.array([math.cos(BL), math.sin(BL), 0])
    d = cyl(g, (0, 0, -7), (0, 0, 7), 13, 1.4); d = U(d, cap(g, s * 5, s * 40, 9, 8.6), 7)
    for p in ((15, 8), (-17, -1)):
        q = (p[0] * .5, p[1] * .5, 0); d = U(d, cap(g, q, (*p, 0), 4), 3); d = U(d, cyl(g, (*p, -3.4), (*p, 3.4), 5.4, .8), 1.2)
        d = S(d, cyl(g, (*p, -9), (*p, 9), 2.6, .1), .4)
    d = S(d, cyl(g, (0, 0, -20), (0, 0, 20), 6.6, .1), .7)
    return mesh('tip', g, d, 4200)

# 5. 시트 바인더 (시트튜브 뒤 귀 두 쪽 + 볼트). 원점 = 시트튜브 축 위 바인더 높이, +y = 시트튜브 위쪽, -x = 뒤
def binder():
    g = Grid((-32, -16, -14), (2, 12, 14), .5)
    d = I(cap(g, (-10, 0, -9), (-10, 0, 9), 8), -(g.x + 60), 0); d = cyl(g, (-20, 0, -9.5), (-20, 0, 9.5), 6.8, 1)
    d = U(d, box(g, (-13, -1, 0), (8, 6.5, 9), 2.5), 5); d = S(d, box(g, (-16, 0, 0), (16, 30, 1.3), .2), .3)
    d = S(d, cyl(g, (0, -30, 0), (0, 30, 0), 13.9, .1), .3)
    return mesh('binder', g, d, 2200)
def binderbolt():
    g = Grid((-28, -8, -18), (-12, 8, 18), .4)
    d = U(cyl(g, (-20, 0, 8), (-20, 0, 14.6), 4.6, .8), cyl(g, (-20, 0, -14), (-20, 0, -8), 4.6, .8)); d = S(d, cyl(g, (-20, 0, 12), (-20, 0, 20), 2.4, .1), .2)
    return mesh('binderbolt', g, d, 1200)

# 6. 드롭바 브레이크 레버 몸체(고무 후드)와 레버. 원점 = 바 중심(후드가 감싸는 자리), +x = 앞. 바깥 +z
def hood():
    g = Grid((-34, -34, -26), (96, 62, 26), .8)
    d = path(g, [(-12, 5, 0), (10, 10, 0), (36, 13, 0), (56, 19, -1), (66, 34, -2)], [17, 17.5, 16, 14.5, 9.5])
    d = U(d, path(g, [(56, 18, -1), (69, 37, -2.5), (66, 45, -3)], [12, 9.5, 8]), 8)
    d = I(d, np.abs(g.z) - 14.6, 6); d = U(d, cap(g, (52, 4, 0), (62, 10, 0), 11), 8)
    d = S(d, cap(g, (-30, -14, 0), (8, -16, 0), 13.5), 5)
    return mesh('hood', g, d, 5200)
def lever():
    g = Grid((30, -112, -22), (92, 26, 22), .7); P = [(62, 12, 1), (70, -10, 2), (70, -40, 4), (62, -72, 7), (54, -92, 9), (56, -101, 10)]
    f = type('G', (), {})(); f.x, f.y = g.x, g.y; f.z = g.z
    d = path(g, P, [7.5, 6.6, 6, 6, 6.2, 4.6]); w = path(g, [(p[0] - 9, p[1], p[2]) for p in P], [8, 7, 6.6, 6.6, 6.8, 5])
    d = S(U(d, cap(g, (58, 14, 0), (66, 4, 0), 9), 6), w, 1.5)
    pad = box(g, (66, -26, 11), (6, 24, 2.2), 2, rotz(4)); d = U(d, pad, 1.5)
    return mesh('lever', g, d, 3600)

# 7. 스템 앞판 달린 스템 끝 (클램프 부분만). 원점 = 핸들바 중심, 몸통은 -x 쪽에서 들어옴
def stemface():
    g = Grid((-34, -28, -28), (30, 28, 28), .6)
    d = cyl(g, (0, 0, -21), (0, 0, 21), 20.5, 1.6); d = U(d, cyl(g, (-34, 0, 0), (-12, 0, 0), 15.5, .1), 7)
    for y in (-17.5, 17.5):
        for z in (-14, 14): d = U(d, cyl(g, (-9, y, z), (13, y, z), 5.6, 1), 3)
    d = S(d, box(g, (2, 0, 0), (.7, 40, 40), .1), .3); d = S(d, cyl(g, (0, 0, -40), (0, 0, 40), 15.9, .1), .3)
    for y in (-17.5, 17.5):
        for z in (-14, 14): d = S(d, cyl(g, (9.5, y, z), (30, y, z), 3.9, .1), .3)
    d = S(d, box(g, (17, 0, 0), (5, 8, 14), 2.5), 1)
    return mesh('stemface', g, d, 6000)
def stemclamp():                                   # 스티어러 쪽. 원점 = 스티어러 축 중앙, +y = 위, 볼트는 뒤(-x)
    g = Grid((-34, -24, -24), (34, 24, 24), .6)
    d = cyl(g, (0, -20, 0), (0, 20, 0), 18.6, 1.4); d = U(d, cyl(g, (8, 0, 0), (34, 0, 0), 15.5, .1), 8); d = U(d, box(g, (-19, 0, 0), (7, 17, 9.5), 3), 4)
    d = S(d, box(g, (-24, 0, 0), (12, 40, .9), .1), .2)
    for y in (-10, 10): d = U(d, cyl(g, (-20, y, -11), (-20, y, 11), 4.6, .8), 1); d = S(d, cyl(g, (-20, y, 9), (-20, y, 20), 2.5, .1), .3)
    d = S(d, cyl(g, (0, 17, 0), (0, 40, 0), 14.4, .1), .4)
    return mesh('stemclamp', g, d, 5000)

# 8. 플랫 마운트 캘리퍼. 원점 = 로터 면(z = 0)과 체인스테이 윗면, +x = 액슬에서 멀어지는 쪽, -z = 바깥
def fmcal():
    g = Grid((-42, -4, -24), (42, 40, 22), .6)
    d = box(g, (0, 16, -8.5), (27, 13, 7), 4); d = U(d, box(g, (0, 16, 8.5), (25, 12.5, 6.5), 4), 2); d = U(d, box(g, (0, 27.5, 0), (18, 5.5, 13), 3.5), 5)
    d = U(d, box(g, (0, 4, -6), (36, 4, 8), 3), 6); d = S(d, box(g, (0, 6, 0), (40, 17, 1.8), .3), .4)
    d = U(d, cyl(g, (0, 15, -14), (0, 15, -18.5), 11.5, 1.5), 1); d = S(d, cyl(g, (0, 15, -17.6), (0, 15, -24), 8, .1), .5)
    d = U(d, cap(g, (20, 24, -8), (31, 28, -8), 5, 4), 3); d = S(d, box(g, (0, 34, 0), (9, 7, 5), 1.5), .8)
    for x in (-29, 29): d = S(d, cyl(g, (x, 6, -6), (x, 20, -6), 4.4, .1), .3)
    return mesh('fmcal', g, d, 5200)

# 9. 뒷변속기 몸체 (평행사변형 · B 너클 · P 너클). 원점 = 행어 볼트, 바깥 +z. P 너클 중심은 PK
PK = (6, -38, 16)
def rdbody():
    g = Grid((-28, -60, -10), (34, 20, 40), .7)
    d = cyl(g, (0, 0, 0), (0, 0, 15), 11, 2); d = U(d, cap(g, (0, -2, 9), (-9, -15, 14), 8.5, 7), 6)
    pl = path(g, [(-9, -15, 17), (0, -30, 25), PK], [8.5, 9.5, 10]); pl = I(pl, np.abs(g.x * .86 + g.y * .5 + 14.5) - 12.5, 4); d = U(d, pl, 5)
    d = U(d, cyl(g, (PK[0], PK[1], 6), (PK[0], PK[1], 26), 12.5, 2.5), 5)
    d = S(d, box(g, (-1, -26, 33), (6, 13, 4.5), 2, rotz(-32)), 1.2); d = U(d, cap(g, (-9, -13, 9), (-20, -10, 9), 5, 4), 4)
    d = S(d, cyl(g, (0, 0, 11.5), (0, 0, 30), 4.4, .1), .5); d = S(d, cyl(g, (PK[0], PK[1], 23), (PK[0], PK[1], 40), 4, .1), .5)
    return mesh('rdbody', g, d, 6000)
def rdcage():                                      # 케이지 바깥판. 원점 = 위 풀리, 아래 풀리는 (0,-56) 쪽. +z 바깥
    g = Grid((-18, -76, -3), (18, 18, 3), .5); d = I(cap(g, (0, 0, 0), (0, -56, 0), 13, 11), np.abs(g.z) - 1.1, .6)
    d = S(d, I(cap(g, (0, -20, 0), (0, -37, 0), 6.2, 5.6), np.abs(g.z) - 9), .5)
    return mesh('rdcage', g, d, 2200)

only = arg[arg.index('--only') + 1].split(',') if '--only' in arg else None
for f in [crown, lambda: drop('dropR', False), lambda: drop('dropL', True), hanger, tip, binder, binderbolt, hood, lever, stemface, stemclamp, fmcal, rdbody, rdcage]: f()
bpy.ops.export_scene.gltf(filepath=os.path.abspath(OUT), export_format='GLB', export_yup=False, export_materials='NONE', export_texcoords=False, export_apply=False)
print('OUT', os.path.getsize(OUT))
