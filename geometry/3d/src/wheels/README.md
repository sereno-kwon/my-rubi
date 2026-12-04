# Partington · Scope 휠 3D 모델 (블렌더)

3D 보기의 휠셋(`../../wheel-<세트>.glb`)을 만드는 스크립트입니다. 블렌더를 파이썬 모듈(`pip install bpy`)로 써서 화면 없이 만듭니다.

| 세트 | 제품 | 림 높이 앞 / 뒤 | 스포크 앞 / 뒤 |
| --- | --- | --- | --- |
| `pt-3944` | Partington R-Series MKII R39/44 | 39 / 44 mm | 20 / 20 (림에서 허브를 감아 다시 림으로 가는 U자 카본 스포크) |
| `pt-31` | Partington R-Series MKII R31/31 | 31 / 31 mm | 20 / 20 |
| `sc-2` · `sc-4` · `sc-6` | Scope Artech 2 · 4 · 6 | 22 · 45 · 65 mm | 18 / 24 (2:1 배열, 납작한 Carbonlite 에어로 스포크) |

- Partington: 무광 카본 림, 모래시계 모양 유광 카본 허브 셸과 채널 플랜지, 은색 프리허브
- Scope: 비늘(에어로스케일) 노멀맵 림, 3D 프린팅 허브를 본뜬 암 · 웹 구조, 라쳇 링
- 타이어는 넣지 않습니다. 3D 보기에서 고른 타이어 폭으로 그립니다. 로고는 넣지 않습니다.

다시 만들기:

```
pip install bpy scipy pillow
python3 build_wheels.py --set all --outdir ../..
python3 render_wheel.py --set sc-4 --views side,q34,hub,rim   # 확인용 렌더 (WHEEL=front 로 앞바퀴)
```

좌표: 미터, x·y = 바퀴 면, z = 액슬(+z 드라이브 쪽, 로터는 -z). 허브 폭은 로드 디스크 기준(앞 ±47, 뒤 ±62 mm)이고, 다른 프레임에서는 3D 보기가 z만 맞춰 늘이거나 줄입니다.
