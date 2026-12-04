# QUOC M3 Pro 3D 모델 (블렌더)

3D 보기(`../../quoc-m3-pro.glb`)의 클릿 슈즈를 만드는 스크립트입니다. 블렌더를 파이썬 모듈(`pip install bpy`)로 써서 화면 없이 만듭니다.

| 파일 | 하는 일 |
| --- | --- |
| `shape.py` | 신발 형상 정의 (평면 윤곽, 높이, 칼라, 광택 테두리 높이). 단위 mm |
| `texgen.py` | 겉면 텍스처 3장 (베이스 컬러, 거칠기, 노멀): 가로 리브, 타공, 테두리 홈, 카본 밑창 |
| `build_shoe.py` | 블렌더로 모델링하고 GLB로 내보냄 (어퍼, 칼라 패딩, 깔창, 다이얼 2개, 가이드, 케이블, 힐·토 패드, 벤트, 클릿) |
| `render.py` | 확인용 Cycles 렌더 (`--views lateral,front34,medial,rear34,top,bottom`) |

다시 만들기:

```
pip install bpy scipy pillow
python3 texgen.py
python3 build_shoe.py --out ../../quoc-m3-pro.glb
```

좌표: 오른발만 담고, 뒤꿈치 끝이 x = 0, 밑창 바닥이 y = -0.007 m, z = 바깥쪽입니다. 왼발은 3D 보기에서 z를 뒤집어 만듭니다.
노멀맵은 three.js가 탄젠트 없이 UV 미분으로 푸는 방식에 맞춰 구웠습니다.
