# 몰튼 SST WIDE 프레임과 포크 → sst.glb
# 실행: blender -b -t 8 --factory-startup -P src/moulton/build_sst.py -- --out sst.glb   (geometry/3d 에서)
# TSR 9 영상 모델(bike.py)을 바탕으로, 휠베이스 1080 · 스택 525 · 리치 377 (SST 수치)에 맞게 옮기고
# 뒤 드롭아웃을 사진(sst.rubiworkshop.com)처럼 스테인리스 열린 형태 + 디스크 마운트로 바꿈. 좌표: BB 원점, x 앞, -y 구동계, z 위, 10 mm = 1
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bike import *
OUT = os.path.abspath(sys.argv[sys.argv.index('--out') + 1])
reset(); m = mats2(); D = build(m)
STACK, REACH, RX, FX, AZ = 525, 377, -446.7, 633.3, -54          # 사이트 데이터의 SST WIDE
dH = V((REACH - HT.x, 0, STACK - HT.z))
def solve2(p, dp, q, dq):
    """BB 를 그대로 두고 p, q 를 dp, dq 만큼 옮기는 1차식"""
    d = p.x * q.z - q.x * p.z; f = lambda a, b: ((a * q.z - b * p.z) / d, (p.x * b - q.x * a) / d)
    X, Z = f(dp.x, dq.x), f(dp.z, dq.z); return lambda v: V((v.x + X[0] * v.x + X[1] * v.z, v.y, v.z + Z[0] * v.x + Z[1] * v.z))
wF = solve2(HT, dH, HB, dH)
CN = CO + CD * 42; wS = solve2(STt, V((-136.8 - STt.x, 0, 428.7 - STt.z)), NODE, wF(NODE) - NODE)      # 시트튜브 72.3°
wR = solve2(RA, V((RX, 0, AZ)) - RA, CN, wS(CN) - CN); dA = V((FX, 0, AZ)) - FA - dH; LA = (FA - HB).dot(AX)
wK = lambda v: v + dH + dA * max(0, (v - HB).dot(AX) / LA)
def warp(o, f):
    apply(o)
    for v in o.data.vertices: v.co = f(v.co / S) * S
# 드롭아웃: 왼쪽 사진에서 읽은 윤곽 (로터 160 mm = 500 px, 축 (552,410))
q = lambda P: [(RX + (552 - a) * .32, AZ + (410 - b) * .32) for a, b in P]
OUTL = [(404, 258), (420, 228), (446, 232), (474, 258), (536, 266), (556, 252), (582, 262), (588, 330), (606, 372), (628, 398), (628, 436), (600, 470), (562, 482), (538, 462), (520, 432), (478, 436), (418, 416), (362, 408), (356, 398), (362, 386), (416, 368), (430, 360), (428, 300)]
HOLE = [(450, 292), (476, 282), (536, 296), (556, 318), (556, 352), (532, 378), (506, 404), (472, 402), (448, 380), (450, 336)]
HANG = [(-433, -57), (-424, -50)]
dl = []
for s in (1, -1):
    d = poly('dp', q(OUTL), -3, 3, m['st']); boo(d, poly('c', q(HOLE), -9, 9)); c = cyl('c', 5.2, -9, 9, c=.1, seg=32); c.location = V((RX, 0, AZ)) * S; boo(d, c)
    if s < 0: d = join('dp', [d, poly('hg', [(RX + 10, AZ - 8), (RX + 8, AZ - 22), (RX + 2, AZ - 34), (RX - 8, AZ - 36), (RX - 14, AZ - 28), (RX - 12, AZ - 12)], -2.9, 2.9, m['st'])])
    else: d = join('dp', [d, poly('tb', q([(404, 172), (440, 170), (452, 196), (470, 262), (436, 250), (420, 226)]), -2.9, 2.9, m['st'])])      # 디스크 마운트 위쪽 귀
    d.data.materials.clear(); d.data.materials.append(m['st']); bevel(d, .9, 3, 40); apply(d); smooth(d, 35); d.location.y = s * 67 * S; dl.append(apply(d))
D['drop'] = join('drop', dl)
n = V((-SX.z, 0, SX.x)); bx = STt - SX * 5 + n * 26; k = box('e', (0, 0, 0), (12, 22, 12), m['pol'], 2); k.matrix_world = Matrix.Translation(bx * S) @ Matrix.Rotation(R(18), 4, 'Y')
D['sclamp'] = join('scl', [lat('scl', [(17.7, -12), (21.5, -12), (22.4, -11), (22.4, 1.5), (21.5, 2.5), (16.2, 2.5)], STt, SX, m['pol'], 72), apply(k), cap('b', 4.4, 4, 0, 2.2, bx + V((-1, -11, 0)), (0, 1, 0), m['st'])])
FRONT = ['fframe', 'fbolts', 'hsL', 'hsU', 'king', 'kingn', 'lnut', 'spig']; SEAT = ['rframe', 'rbolts', 'cup', 'cone', 'cins', 'sclamp']
REAR = ['tri', 'pbolt', 'coll']
FORK = ['fork', 'stir', 'steer', 'adj', 'bump', 'rod'] + [a + b + c for a in ('lk',) for b in 'oi' for c in 'LR'] + ['rsL', 'rsR'] + [f'{a}{b}{c}' for a in ('lb', 'ln', 'lw') for b in 'rmf' for c in 'LR'] + [f'fw{j}{k}{t}' for j in 'rf' for k in 'oi' for t in 'LR']
# 케이블: 헤드 옆 스토퍼 → 킹핀 아래 이음 → BB 쪽 (사진처럼 가는 와이어 둘)
for s in (1, -1):
    a, b, c = V((372, s * 26, 461)), V((119, s * 24, 199)), V((38, s * 24, 112)); u = (a - b).normalized()
    D[f'cw{s}'] = join('cw', [rod('w', a, c, .8, m['st'], 8), lat('cc', [(0, -22), (3.4, -22), (4.4, -20), (4.4, 20), (3.4, 22), (0, 22)], b, u, m['stm'], 24), lat('cs', [(0, -8), (3.6, -8), (4.4, 0), (4.4, 7), (0, 7)], a, u, m['al'], 24)]); FRONT.append(f'cw{s}')
    D[f'cx{s}'] = lat('cx', [(0, -9), (4.2, -9), (4.2, 9), (0, 9)], c, u, m['st'], 24); FRONT.append(f'cx{s}')
LIM = dict(fframe=22000, rframe=26000, tri=26000, fork=13000, stir=9000, cone=3000)
G = {'frame': [], 'fork': []}
for names, f, g in ((FRONT, wF, 'frame'), (SEAT, wS, 'frame'), (REAR, wR, 'frame'), (['drop'], lambda v: v, 'frame'), (FORK, wK, 'fork')):
    for n in names:
        o = D[n]; warp(o, f)
        k = sum(len(p.vertices) - 2 for p in o.data.polygons); L = LIM.get(n) or (1200 if k > 1600 else 0)
        if L and k > L:
            bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bm.to_mesh(o.data); bm.free()
            z = o.modifiers.new('d', 'DECIMATE'); z.ratio = L / k; apply(o); smooth(o, 40)
        G[g].append(o)
keep = []
MAP = dict(paint='paint', pol='pol', al='al', st='st', stm='st', hole='dark', cut='dark', blk='blk', ano='blk', rub='rub', grn='grn', reds='red', blu='grn', brs='pol', wht='al', amb='al', rot='st', chain='st', grip='blk')
SM = {}
for o in G['frame'] + G['fork']:
    for i, x in enumerate(o.data.materials):
        k = 'SST_' + MAP.get((x.name if x else 'st').split('.')[0], 'st')
        if k not in SM: SM[k] = bpy.data.materials.new(k)
        o.data.materials[i] = SM[k]
for g, L in G.items(): o = join(g, L); o.name = o.data.name = 'SST_' + g; keep.append(o)
for o in list(bpy.data.objects):
    if o not in keep: bpy.data.objects.remove(o)
for o in keep: print('SST', o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), [x.name for x in o.data.materials])
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True, export_yup=True, export_normals=True, export_materials='EXPORT', export_texcoords=False)
print('SST saved', os.path.getsize(OUT))
