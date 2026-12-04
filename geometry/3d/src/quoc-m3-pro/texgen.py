# 슈즈 겉면 텍스처: 베이스 컬러(흰 TPU + 타공 + 카본 바닥), 거칠기(ORM), 노멀(가로 리브 + 타공 + 테두리 홈)
# UV: u = x / L (뒤꿈치 0 → 발끝 1), v = phi (바깥쪽 칼라 끝 0 → 바닥 → 안쪽 칼라 끝 1)
import numpy as np
from PIL import Image
from shape import *

NU, NV = 2048, 2048
N_RIB = 200                       # 둘레 한 바퀴의 리브 수 (정수라야 위 가운데 이음매가 안 보임)


def ring_theta(x, phi):
    tl, tm = theta_ends(x)
    return tl - phi * (tl - (tm - 2 * np.pi))


def build():
    u = (np.arange(NU) + 0.5) / NU
    v = (np.arange(NV) + 0.5) / NV
    X = np.clip(u * L, 0.05, L - 0.05)
    th = np.empty((NV, NU))
    for i, x in enumerate(X):
        th[:, i] = ring_theta(x, v)
    Xg = np.broadcast_to(X, (NV, NU))
    p = section_point(Xg, th)                 # (NV, NU, 3)
    y = p[..., 1]
    # 둘레 길이 (열마다 누적)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=-1)
    s = np.vstack([np.zeros((1, NU)), np.cumsum(seg, 0)])
    Ptot = s[-1]
    closed = np.array([abs(theta_ends(x)[0] - np.pi / 2) < 1e-6 and abs(theta_ends(x)[1] - np.pi / 2) < 1e-6 for x in X])
    d = np.where(s < Ptot / 2, s, s - Ptot)          # 위 가운데에서 잰 거리. + 바깥쪽, - 안쪽
    ds_dv = np.gradient(s, axis=0) * NV              # mm per v
    dx_du = L
    b = yb(Xg)
    hb = y - b                                        # 바닥에서 잰 높이
    bandH = band(Xg)
    lat = d > 0

    # 영역
    carbon = hb < 1.5
    bandz = (hb < bandH) & ~carbon
    upper = ~carbon & ~bandz

    # 높이 맵 (mm)
    rib = (0.5 + 0.5 * np.cos(2 * np.pi * N_RIB * v))[:, None] ** 1.5
    h = 0.09 * rib * np.where(upper, 1.0, np.where(bandz, 0.45, 0.0))
    # 테두리 경계 홈 (용착 라인)
    h -= 0.16 * np.exp(-((hb - bandH) / 0.35) ** 2) * ~carbon
    # 카본 경계 단차
    h -= 0.25 * np.exp(-((hb - 1.5) / 0.3) ** 2)

    # 타공: 육각 배열 3.6 mm, 지름 1.1 mm
    pitch = 3.6
    row = np.round(d / (pitch * 0.866))
    xo = (row % 2) * pitch / 2
    col = np.round((Xg - xo) / pitch)
    cx = col * pitch + xo
    cy = row * pitch * 0.866
    rr = np.hypot(Xg - cx, d - cy)
    rng = np.random.default_rng(7)
    # 구역: 앞발 (바깥·안쪽, 위 가운데 띠 일부) + 다이얼·가이드 사이 발등
    def ell(x0, x1, d0, d1):
        ex = (Xg - (x0 + x1) / 2) / ((x1 - x0) / 2)
        ed = (d - (d0 + d1) / 2) / ((d1 - d0) / 2)
        return ex ** 2 + ed ** 2
    zone = (ell(168, 252, -42, 66) < 1) & (hb > bandH + 4)
    zone &= ~((d > -6) & (d < 6) & (Xg > 236))      # 발끝 위 가운데는 비움
    zone |= (ell(112, 192, -26, 34) < 1) & (hb > bandH + 6)
    # 구역 가장자리는 듬성듬성
    jitter = rng.random((4096, 4096))
    key = (np.mod(col.astype(int), 4096), np.mod(row.astype(int), 4096))
    keep = jitter[key] > 0.0
    edge = np.minimum(ell(168, 252, -42, 66), ell(112, 192, -26, 34))
    keep &= edge < 0.97
    dots = zone & keep & ~closed[None, :] | zone & keep
    hole = np.clip(1 - (rr - 0.45) / 0.18, 0, 1) * dots
    h -= 0.45 * hole

    # 노멀 (OpenGL: +x = +u, +y = +v)
    dh_du = np.gradient(h, axis=1) * NU / dx_du
    dh_dv = np.gradient(h, axis=0) / np.maximum(ds_dv / NV, 1e-3)
    n = np.stack([-dh_du * 1.0, -dh_dv * 1.0, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    nimg = ((n * 0.5 + 0.5) * 255).round().astype(np.uint8)

    # 베이스 컬러
    white = np.array([0.935, 0.935, 0.925])
    base = np.broadcast_to(white, (NV, NU, 3)).copy()
    base[bandz] = [0.95, 0.95, 0.945]
    base[carbon] = [0.035, 0.036, 0.04]
    base *= (1 - 0.62 * hole)[..., None]
    base *= (1 - 0.025 * rib * upper)[..., None]
    srgb = np.where(base <= 0.0031308, base * 12.92, 1.055 * np.power(base, 1 / 2.4) - 0.055)
    cimg = (np.clip(srgb, 0, 1) * 255).round().astype(np.uint8)

    # ORM: R 차폐, G 거칠기, B 금속
    rough = np.where(carbon, 0.5, np.where(bandz, 0.2, 0.36)) + 0.35 * hole
    ao = 1 - 0.5 * hole
    orm = np.stack([ao, np.clip(rough, 0, 1), np.zeros_like(ao)], -1)
    oimg = (orm * 255).round().astype(np.uint8)

    # 이미지 위쪽 = v 1 이므로 위아래 뒤집어 저장
    Image.fromarray(np.flipud(cimg)).save('tex_base.png')
    Image.fromarray(np.flipud(nimg)).save('tex_normal.png')
    Image.fromarray(np.flipud(oimg)).save('tex_orm.png')
    print('ok', Ptot.min(), Ptot.max(), dots.sum())


if __name__ == '__main__':
    build()
