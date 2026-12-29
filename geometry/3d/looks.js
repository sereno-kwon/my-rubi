// 모델별 실제 생김새 (3D 보기 전용). 치수는 ../brands/*.json, 여기에는 공식 사진·제원에서 읽은 모양만 둠.
//  tubes: 튜브 바깥지름 [탑, 다운, 시트, 헤드, 체인스테이, 시트스테이] mm (제원에 없으면 사진 비율로 잰 값)
//  crown: 'cast' 뚫린 주조 크라운 | 'uni' 유니크라운 / bend: 블레이드가 휘기 시작하는 자리 (0~1, 1 = 곧은 포크)
//  mount: 'flat' 플랫 마운트 | 'post' / yoke: 드라이브 쪽 체인스테이 앞부분이 납작한 판 / guides: 다운튜브 밑 케이블 가이드 색
//  colors: [이름, 색, 글자색, 글자 테두리, 무늬]. 첫 번째가 기본
export const LOOKS = {
  crust: {
    _: { tubes: [28.6, 34.9, 28.6, 38, 21, 16], crown: 'cast', bend: 0.6, mount: 'flat', guides: 'brass', badge: true, seat: 'binder', tire: 'tan', dt: 'CRUST' },
    'Bombora': {
      tubes: [28.6, 34.9, 28.6, 37, 21, 16], yoke: true, tt: 'BOMBORA', cs: 'WHERE DID ALL THE MERMAIDS GO?',
      colors: [['파스텔 바이올렛', '#c68fab', '#6fb0e6', '#1d1d2b'], ['터콰이즈 마블 (블루러그)', '#2aa9b8', '#e0402c', '#1d1d2b', 'marble']],
      src: 'https://crustbikes.com/products/bombora',
    },
  },
};
export const lookOf = (brand, model) => { const b = LOOKS[brand]; return b ? { ...(b._ || {}), ...(b[model] || {}) } : null; };
