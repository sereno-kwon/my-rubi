# QUOC M3 Pro (오른발) 형상 정의. 단위 mm, 신발 좌표: x = 발끝 방향, y = 위, z = 바깥쪽(lateral)
# 원점: 뒤꿈치 끝, 밑창 바닥보다 7 mm 위 (3D 보기의 기존 절차형 신발과 같은 기준)
import numpy as np
from scipy.interpolate import PchipInterpolator as P

L = 279.5                      # 신발 길이 (EU42 전후)


def _f(xs, ys):
    return P(np.array(xs, float), np.array(ys, float), extrapolate=True)


# 평면 윤곽: 바깥쪽 zl(+), 안쪽 zm(-)
_zl = _f([0, 35, 70, 110, 150, 185, 210, 240, 262, L], [33, 34, 36, 40, 45, 50, 48.5, 43, 37, 31])
_zm = _f([0, 35, 70, 110, 150, 185, 210, 240, 262, L], [-32, -33, -31, -30, -38, -47, -50.5, -49.5, -46, -41])
# 윗선(라스트 높이), 바닥(밑창 아랫면)
_ht = _f([0, 40, 70, 95, 112, 124, 150, 185, 215, 245, 265, L], [122, 122, 116, 100, 88, 82, 70, 57, 47, 39, 32, 24])
# 칼라(발목 입구) 높이: 바깥쪽이 조금 낮음
_col = _f([0, 12, 40, 66, 88, 104, 114, 124], [84, 84, 67, 58, 61, 71, 82, 96])
# 광택 테두리(아랫단) 높이: 밑창 바닥 기준
_band = _f([0, 25, 60, 110, 170, 215, 245, 262, L], [30, 28, 20, 9, 9, 12, 19, 24, 26])

RH, RT, RS = 30.0, 46.0, 20.0  # 뒤꿈치 평면 반경, 발끝 평면 반경, 발끝 옆면 반경
HB = 9.0                       # 바닥에서 최대 폭까지 높이


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def yb(x):
    """밑창 아랫면 높이 (발끝 쪽 토 스프링)"""
    return -7.0 + 8.0 * sstep(0.70 * L, L, x) ** 1.7


def ends(x):
    fh = np.sqrt(np.clip(1 - (1 - np.clip(x / RH, 0, 1)) ** 2, 0, 1))
    ft = np.sqrt(np.clip(1 - ((x - (L - RT)) / RT) ** 2, 0, 1)) * (x > L - RT) + (x <= L - RT)
    fs = np.sqrt(np.clip(1 - ((x - (L - RS)) / RS) ** 2, 0, 1)) * (x > L - RS) + (x <= L - RS)
    return fh, ft, fs


def outline(x):
    zl, zm = _zl(x), _zm(x)
    fh, ft, _ = ends(x)
    ctip = -6.0
    c0 = (zl + zm) / 2
    c = c0 + (ctip - c0) * sstep(L - RT, L, x)
    f = fh * ft
    return c + (zl - c) * f, c + (zm - c) * f, c


def ht(x):
    return _ht(x)


def collar(x, lateral):
    v = _col(x) + np.where(lateral, -2.0, 1.5) * sstep(0, 25, x)
    return np.where(x > 124, 999.0, v)


def band(x):
    return _band(x)


def section_point(x, th):
    """단면 위 한 점. th: 0 = 바깥쪽 수평, pi/2 = 위, -pi/2 = 바닥, pi = 안쪽"""
    x = np.asarray(x, float)
    th = np.asarray(th, float)
    zl, zm, c = outline(x)
    ct, st = np.cos(th), np.sin(th)
    lat = ct >= 0
    W = np.where(lat, zl - c, c - zm)
    b = yb(x)
    ym = b + HB
    top = ht(x)
    up = st >= 0
    a_st = np.abs(st)
    a_ct = np.abs(ct)
    Wt = W * (1 - 0.13 * a_st ** 2)
    pz = 0.6 + 0.3 * sstep(150, 265, x)
    y_up = ym + (top - ym) * a_st ** 0.9
    z_up = Wt * a_ct ** pz
    y_dn = ym - HB * a_st ** 0.32
    z_dn = W * (1 - 0.03 * a_st) * a_ct ** 0.28
    y = np.where(up, y_up, y_dn)
    z = c + np.sign(ct + 1e-12) * np.where(up, z_up, z_dn)
    # 발끝: 옆에서 본 모양도 둥글게 (가운데 높이로 모음)
    _, _, fs = ends(x)
    ymid_t = b + 7.5
    y = ymid_t + (y - ymid_t) * fs
    # 뒤꿈치 곡선: 힐컵 볼록 (y=32에서 가장 뒤)
    w0 = 1 - sstep(0, 45, x)
    sh = np.where(y > 32, 6.0 * ((y - 32) / 58) ** 2, 4.0 * ((32 - y) / 39) ** 2)
    xx = x + sh * w0
    return np.stack([xx, y, z], -1)


def theta_ends(x):
    """칼라 구간이면 바깥·안쪽 끝 각도, 아니면 위 가운데 (pi/2, pi/2)"""
    zl, zm, c = outline(x)
    b = yb(x)
    ym = b + HB
    top = ht(x)
    out = []
    for lat in (True, False):
        cv = collar(x, lat)
        r = np.clip((cv - ym) / max(top - ym, 1e-6), 0, 1)
        s = r ** (1 / 0.9)
        a = np.arcsin(np.clip(s, 0, 1))
        out.append(a if lat else np.pi - a)
    return out[0], out[1]
