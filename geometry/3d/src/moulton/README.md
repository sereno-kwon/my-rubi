# 몰튼 SST WIDE 프레임과 포크 (블렌더)

몰튼 TSR 9 3D 영상에 쓴 모델을 가져와 SST WIDE 에 맞게 고친 것입니다. 결과는 `../../sst.glb` 입니다.

- `kit.py`, `bike.py`: 영상 모델의 프레임, 포크, 서스펜션. 시트스테이 가로대만 50 mm 타이어에 닿지 않게 옮겼습니다.
- `build_sst.py`: 스택 525, 리치 377, 시트튜브 72.3°, 휠베이스 1080 에 맞추고, 뒤 드롭아웃을 스테인리스와 디스크 마운트로 바꾼 뒤 면 수를 줄여 내보냅니다.

사진과 제원: https://sst.rubiworkshop.com

```
blender -b --factory-startup -P src/moulton/build_sst.py -- --out sst.glb      # geometry/3d 폴더에서
```

파일을 바꾸면 `index.html` 의 `sst.glb?v=` 숫자를 올립니다. SST WIDE 는 사이즈가 하나라 프레임 형상이 고정이고, 안장 높이 · 콕핏 · 라이더는 다른 모델처럼 치수를 따라 변합니다.
