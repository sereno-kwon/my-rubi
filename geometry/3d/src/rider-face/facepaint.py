# rider.glb 에 정점 색(COLOR_0)을 넣음: 피부색에 곱하는 배율(선형). 머리카락 · 눈썹 · 입술 · 볼 · 코끝 · 귀 · 수염 그림자 · 주변 차폐(AO)
# 실행: python3 facepaint.py 원본.glb 결과.glb [--preview]
# 좌표(rider.glb 월드, 기본 자세): x = 옆, y = 위, z = 앞. 코끝 (0, 1.579, 0.168), 눈 (±0.032, 1.618, 0.135), 입 (0, 1.548, 0.146)
import sys, os, json, struct
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glbio import rider
import bpy  # noqa: F401 (mathutils 를 쓰려면 먼저 불러와야 함)
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SRC, DST = sys.argv[1], sys.argv[2]
j, binc, prim, P, N, I, hw = rider(SRC)
n = len(P)
x, y, z = P[:, 0], P[:, 1], P[:, 2]
ax = np.abs(x)


def ss(e0, e1, v):
    t = np.clip((v - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def mix(col, target, m):
    return col * (1 - m[:, None]) + np.asarray(target)[None, :] * m[:, None]


col = np.ones((n, 3))
headish = (y > 1.5)

# 귀
ear = ((ax - 0.078) / 0.024) ** 2 + ((y - 1.605) / 0.034) ** 2 + ((z - 0.032) / 0.026) ** 2
ear_m = np.clip(1.3 - ear, 0, 1) * ss(0.058, 0.066, ax)

# 머리카락: 앞뒤 위치(z)에 따라 머리선 높이가 달라짐
Yh = np.where(z < 0.0, 1.552,
     np.where(z < 0.055, 1.552 + (z - 0.0) / 0.055 * 0.03,
     np.where(z < 0.075, 1.59,
     np.where(z < 0.13, 1.645 + (z - 0.075) / 0.055 * 0.05, 1.70))))
side_ok = np.where((z > 0.055) & (z < 0.13), np.maximum(ss(0.044, 0.06, ax), ss(1.655, 1.675, y)), 1.0)   # 구레나룻 · 관자놀이는 옆면만 (정수리는 전부)
hair = ss(-0.004, 0.005, y - Yh) * side_ok * (1 - ss(0.3, 0.9, ear_m)) * headish
hair *= np.where(z > 0.13, ss(-0.002, 0.006, y - 1.70), 1)

# 눈썹 (안경 위로 살짝 보임)
bx = np.clip((ax - 0.010) / 0.046, 0, 1)
brow_c = 1.6335 + 0.0055 * np.sin(np.pi * bx) - 0.002 * bx
brow = (np.abs(y - brow_c) < 0.0042) * ((ax > 0.010) & (ax < 0.058)) * (z > 0.105) * (N[:, 2] > 0.25)
brow = brow * (1 - ss(0.0028, 0.0042, np.abs(y - brow_c))) * (1 - ss(0.052, 0.058, ax))

# 입술
lip_e = (x / 0.024) ** 2 + ((y - 1.5485) / 0.0105) ** 2
lips = np.clip(1.25 - lip_e * 1.25, 0, 1) ** 0.6 * (z > 0.128) * (N[:, 2] > 0.2)

# 볼 · 코끝 · 귀 붉은 기
cheek = np.exp(-(((ax - 0.046) / 0.022) ** 2 + ((y - 1.586) / 0.02) ** 2 + ((z - 0.124) / 0.03) ** 2))
nose = np.exp(-((x / 0.013) ** 2 + ((y - 1.58) / 0.012) ** 2 + ((z - 0.165) / 0.015) ** 2))

# 수염 그림자: 윗입술 · 턱 · 턱선 (입술 제외)
beard = ss(1.565, 1.556, y) * ss(1.488, 1.505, y) * ss(0.02, 0.05, z) * headish
beard *= (1 - np.clip(lips * 1.5, 0, 1)) * (1 - ear_m) * ss(0.3, 0.85, hw)   # 목으로 내려가지 않게 얼굴(머리뼈)만
beard *= np.where(z > 0.12, ss(0.0, 0.004, 1.567 - y), 1)

# 배율 (피부 기본색 #c79f84 기준, 선형)
col = mix(col, [1.02, 0.93, 0.93], np.clip(cheek * 0.8, 0, 1))
col = mix(col, [1.04, 0.90, 0.90], np.clip(nose * 0.7, 0, 1))
col = mix(col, [1.0, 0.88, 0.87], ear_m * 0.8)
col = mix(col, [0.72, 0.74, 0.82], beard * 0.7)
col = mix(col, [0.80, 0.47, 0.52], lips)
col = mix(col, [0.13, 0.13, 0.13], brow)
col = mix(col, [0.045, 0.045, 0.047], hair)

# 주변 차폐: 머리 · 목 정점에서 반구로 짧은 광선
tri = [tuple(t) for t in I]
bvh = BVHTree.FromPolygons([tuple(p) for p in P], tri, all_triangles=True)
rng = np.random.default_rng(3)
K = 40
dirs = rng.normal(size=(K, 3)); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
ao = np.ones(n)
for i in np.where(y > 1.45)[0]:
    nn = N[i]
    d = np.where((dirs @ nn)[:, None] < 0, -dirs, dirs)
    p0 = Vector(P[i] + nn * 0.0012)
    hit = 0.0
    for dv in d:
        loc, nrm, idx, dist = bvh.ray_cast(p0, Vector(dv), 0.028)
        if loc is not None:
            hit += (1 - dist / 0.028) * float(np.dot(dv, nn))
    ao[i] = 1 - 0.85 * hit / (K * 0.5)
ao = np.clip(ao, 0.45, 1)
col *= ao[:, None]
col = np.clip(col, 0, 1.0)
print('hair', (hair > 0.5).sum(), 'brow', (brow > 0.5).sum(), 'lips', (lips > 0.5).sum(), 'beard', (beard > 0.5).sum(), 'ao<0.8', (ao < 0.8).sum())

# COLOR_0 (선형, 정규화 unsigned byte VEC4) 로 이어 붙여 저장
c8 = np.c_[np.round(col * 255), np.full(n, 255)].astype(np.uint8)
pad = (-len(binc)) % 4
newbin = bytearray(binc) + b'\x00' * pad
off = len(newbin); newbin += c8.tobytes()
newbin += b'\x00' * ((-len(newbin)) % 4)
j['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': c8.nbytes, 'byteStride': 4, 'target': 34962})
j['accessors'].append({'bufferView': len(j['bufferViews']) - 1, 'componentType': 5121, 'normalized': True, 'count': n, 'type': 'VEC4'})
prim['attributes']['COLOR_0'] = len(j['accessors']) - 1   # 이미 있으면 새 것으로 바꿔 가리킴 (옛 바이트는 남지만 쓰이지 않음)
j['buffers'][0]['byteLength'] = len(newbin)
js = json.dumps(j, separators=(',', ':')).encode()
js += b' ' * ((-len(js)) % 4)
out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(newbin)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(newbin), 0x004E4942) + bytes(newbin)
open(DST, 'wb').write(out)
np.save(os.path.join(os.path.dirname(os.path.abspath(DST)), 'facecol.npy'), col)
print('saved', DST, len(out))
