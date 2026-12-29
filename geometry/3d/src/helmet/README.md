# 로드 헬멧 3D 모델 (블렌더)

3D 보기 라이더의 헬멧(`../../helmet.glb`)을 만드는 스크립트입니다.

## 지금 쓰는 것: `build_helmet_pro.py` (선수용)

카스크 프로톤 아이콘의 공식 앞 · 옆 · 뒤 사진(kask.com)을 보고 옆선, 폭, 통풍구 배치를 맞췄습니다. 로고와 제품 이름은 넣지 않았습니다.

```
blender -b -P build_helmet_pro.py -- --out ../../helmet.glb
```

`--png 경로` 를 붙이면 확인용 화면 5장도 만듭니다. 파일을 바꾸면 `index.html` 의 `helmet.glb?v=` 숫자를 올립니다.

## 예전 것: `build_helmet.py` (에어로, 처음부터 새로 설계)

1. 옆선(윗선 높이) · 평면(최대 반폭) · 아랫단 높이 세 곡선으로 단면을 로프트한 바깥 셸에, 아랫단끼리 이은 바닥을 붙여 닫힌 덩어리를 만듭니다. 평면은 앞이 넓고 꼬리로 좁아지는 물방울 모양입니다.
2. 라이더 머리 모양(머리 정점의 볼록 껍질 + 여유)을 그대로 파내서, 앞 · 옆은 얇고 꼬리는 꽉 찬 EPS가 되게 합니다.
3. 꼬리를 수직으로 잘라낸 캄 테일 면(셸 색), 이마 아치형 흡입구, 정수리 NACA 덕트 2개(얕은 홈 + 뒤 끝 관통구), 이마 옆에서 꼬리까지 이어지는 디자인 홈, 꼬리면 배출구 2개, 아랫단 트림, 리텐션 크래들 · 다이얼

3D 보기에서 셸은 무광 그레이(`M.helmet`), 턱끈은 납작한 웨빙 리본과 귀 아래 분배기 · 버클(`helmetStraps`)로 그립니다.

```
pip install bpy scipy
python3 head_to_hl.py ../../rider.glb        # 라이더 머리가 바뀌었을 때만 (head_hl.npy)
python3 build_helmet.py --out ../../helmet.glb
python3 render_helmet.py --views side,q,top,back,front,under   # 확인용 렌더
```

예전 것: `build_helmet_climb.py` (통풍구 18개 클라이밍 타입, 타원체 셸 방식)

좌표: 머리 반경 = 1, x 앞 · y 위 · z 옆 (3D 보기의 헬멧 그룹 hl 과 같음).
