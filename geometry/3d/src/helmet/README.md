# 로드 헬멧 3D 모델 (블렌더)

3D 보기 라이더의 헬멧(`../../helmet.glb`)을 만드는 스크립트입니다. 특정 제품 형상이나 로고는 아닙니다.

- 가벼운 클라이밍 헬멧 느낌: 바깥 셸(유광) + 두께 있는 EPS(무광 블랙), 통풍구 18개(앞뒤로 긴 채널, 이마 쪽은 아랫단 가까이까지 내려와 흡입구 역할)는 불리언으로 실제로 뚫었습니다
- 아랫단은 이마에서 높고, 관자놀이로 내려왔다가 귀 위에서 살짝 올라가고, 뒤통수로 내려가는 선입니다
- 아랫단 트림, 뒤통수 리텐션 크래들과 다이얼
- 재질 이름 `HELMET_shell` · `HELMET_eps` · `HELMET_trim` 은 3D 보기에서 앱 재질(헬멧 색 등)로 바꿔 씁니다

```
pip install bpy scipy
python3 build_helmet.py --out ../../helmet.glb
python3 render_helmet.py --views side,q,front,back   # 확인용 렌더
```

좌표: 머리 반경 = 1, x 앞 · y 위 · z 옆 (3D 보기의 헬멧 그룹과 같음). 턱끈은 3D 보기에서 그립니다.
