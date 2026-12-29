# 3D 보기 원본

페이지가 읽는 파일은 `../parts.glb`(프레임 부품)와 `../rider2.glb`(라이더)이고, 여기에는 그 파일을 만드는 블렌더 스크립트가 있습니다. 블렌더 5.3에서 확인했습니다.

## frame-parts
튜브 끝에 놓는 주조, 단조 부품(크라운, 드롭아웃, 행어, 시트 바인더, 캘리퍼)입니다. `sdf.py`가 형상 함수, `build_parts.py`가 부품 정의와 내보내기입니다.

    blender -b -P build_parts.py -- --out ../../parts.glb

튜브는 여기 없습니다. `index.html`의 `tubeLoft`가 지오메트리 수치로 그때그때 그려서, 사이즈가 바뀌면 길이와 각도가 함께 바뀝니다.

## rider
`human.py`가 몸(MakeHuman/MPFB, CC0)을 만들고, `build_rider.py`가 옷을 입혀 천 시뮬레이션을 한 뒤 내보냅니다. `pose.json`은 페이지에서 꺼낸 라이딩 자세의 뼈 행렬입니다. 옷 주름이 이 자세에서 가장 자연스럽도록 맞춰 놓았습니다.

## 모델 추가
치수는 `/geometry/brands/*.json`, 생김새(포크 종류, 러그, 공식 색, 글자)는 `../looks.js`에 적습니다. 항목 뜻은 `looks.js` 맨 위에 있습니다.
부품 파일이나 `looks.js`를 바꾸면 `index.html`의 `?v=` 숫자를 올려야 방문자에게 새 파일이 갑니다.
