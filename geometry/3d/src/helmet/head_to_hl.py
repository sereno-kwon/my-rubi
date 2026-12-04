# 라이더 머리 정점을 헬멧 좌표(hl, 머리 반경 1)로 옮겨 head_hl.npy 로 저장. 3D 보기 prepRig · buildRiderRig 와 같은 계산
# 실행: python3 head_to_hl.py ../../rider.glb   (../rider-face/glbio.py 를 씀)
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'rider-face')); sys.path.insert(0, HERE)
from glbio import rider
j, binc, prim, P, N, I, hw = rider(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', '..', 'rider.glb'))
h = hw > 0.9
mn, mx = P[h].min(0), P[h].max(0)
hr = (mx[2] - mn[2]) / 2 * 0.93
hc = np.array([0, mx[1] - hr * 1.02, mn[2] + hr * 0.96])
sel = hw > 0.3
g = np.c_[(P[sel, 2] - hc[2]) / hr, (P[sel, 1] - hc[1]) / hr, -P[sel, 0] / hr] - np.array([-0.04, 0.1, 0])   # 헬멧 그룹 위치 (-0.04, 0.1) hr
a = -0.1                                                                                                   # 헬멧 그룹 기울기 0.1 rad 되돌림
R = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
np.save(os.path.join(HERE, 'head_hl.npy'), g @ R.T)
print('saved', len(g))
