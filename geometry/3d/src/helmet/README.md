# 로드 헬멧 3D 모델 (블렌더)

3D 보기 라이더의 헬멧(`../../helmet.glb`)을 만드는 스크립트입니다. 특정 제품 형상이나 로고는 아닙니다.

- 지금 쓰는 것: `build_helmet.py` 에어로 타입 (길고 매끈한 셸, 이마 흡입구 3 · 정수리 슬롯 2 · 뒤 배출구 3)
- 예전 것: `build_helmet_climb.py` 가벼운 클라이밍 타입 (통풍구 18개)
- 3D 보기에서 셸은 무광 그레이(`M.helmet`), 턱끈은 납작한 웨빙 리본과 귀 아래 분배기 · 버클로 그립니다(`helmetStraps`)

- 바깥 셸 + 두께 있는 EPS(무광 블랙), 통풍구는 불리언으로 실제로 뚫었습니다
- 아랫단은 이마에서 높고, 관자놀이로 내려왔다가 귀 위에서 살짝 올라가고, 뒤통수로 내려가는 선입니다
- 아랫단 트림, 뒤통수 리텐션 크래들과 다이얼
- 재질 이름 `HELMET_shell` · `HELMET_eps` · `HELMET_trim` 은 3D 보기에서 앱 재질(헬멧 색 등)로 바꿔 씁니다

```
pip install bpy scipy
python3 build_helmet.py --out ../../helmet.glb
python3 render_helmet.py --views side,q,front,back   # 확인용 렌더
```

좌표: 머리 반경 = 1, x 앞 · y 위 · z 옆 (3D 보기의 헬멧 그룹과 같음). 
