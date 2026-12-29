// 모델별 실제 생김새 (3D 보기 전용). 치수는 ../brands/*.json, 여기에는 공식 사진·제원에서 읽은 모양만 둠.
//  tubes: 튜브 바깥지름 [탑, 다운, 시트, 헤드, 체인스테이, 시트스테이] mm (제원에 없으면 사진 비율로 잰 값)
//  crown: cast 뚫린 주조 크라운 | seg 어깨가 각진 관 크라운 | uni 유니크라운 | lug 가는 러그 크라운 | carbon 카본 포크 | susp 서스펜션
//  bend: 블레이드가 휘기 시작하는 자리 (0~1, 1 = 곧은 포크) / taper: 헤드튜브 아래 지름 / lugs: 러그 / rocker: 검은 로커 드롭아웃
//  yoke: 드라이브 쪽 체인스테이 앞부분이 납작한 판 / guides: 다운튜브 밑 케이블 가이드 색 / brake: 공식 구성의 브레이크
//  dt · tt · cs: 다운튜브 · 탑튜브 · 체인스테이 글자, font · ttFont: 블록 글자가 아닐 때의 글꼴 ($ = 크기)
//  colors: [이름, 색, 글자색, 글자 테두리, 무늬(marble · speckle · crackle), 마감(gloss · matte · metal), 추가]. 첫 번째가 기본
//    추가: head 헤드튜브 색, fork 포크 색, fade [뒤 색, 앞 색, 시작, 끝], forkFade [위, 아래], dots 무늬 색, tt 탑튜브 글자색
const SERIF = '700 $px "Rockwell","Roboto Slab",Georgia,serif', HAND = '700 $px "Segoe Print","Bradley Hand","Comic Sans MS",cursive', FAT = '900 $px "Cooper Black","Arial Black",Impact,sans-serif', COND = '700 $px "Arial Narrow",Impact,sans-serif';
const P = 'https://crustbikes.com/products/', VIOLET = ['파스텔 바이올렛', '#c68fab', '#6fb0e6', '#1d1d2b'];
export const LOOKS = {
  crust: {
    _: { tubes: [28.6, 34.9, 28.6, 38, 21, 16], crown: 'cast', bend: 0.6, mount: 'flat', guides: 'brass', badge: true, seat: 'binder', tire: 'tan', dt: 'CRUST' },
    'Bombora': {
      tubes: [28.6, 34.9, 28.6, 37, 21, 16], yoke: true, tt: 'BOMBORA', cs: 'WHERE DID ALL THE MERMAIDS GO?',
      colors: [VIOLET, ['터콰이즈 마블 (블루러그)', '#2aa9b8', '#e0402c', '#1d1d2b', 'marble']], src: P + 'bombora',
    },
    'Celos Bombora': {
      tubes: [28.6, 34.9, 28.6, 46, 21, 16], yoke: true, crown: 'carbon', bend: 1, tt: 'BOMBORA',
      colors: [['시 몬스터 그린', '#127357', '#c7a6e0', '#1d1d2b', 'marble', 'gloss', { dots: ['10,14,48'] }], VIOLET], src: P + 'celos-bombora',
    },
    'ENVE Bombora': {
      tubes: [28.6, 34.9, 28.6, 37, 21, 16], taper: 50, yoke: true, crown: 'carbon', bend: 1, tt: 'BOMBORA', cs: 'WHERE DID ALL THE MERMAIDS GO?',
      colors: [VIOLET], src: P + 'crust-x-enve-bombora',
    },
    'Evasion': {
      tubes: [28.6, 34.9, 28.6, 38, 21, 16], rocker: true, yoke: true,
      colors: [['오렌지 스페클 (블루러그)', '#f0a020', '#1c1c1c', null, 'speckle', 'gloss', { dots: ['#efe9da', '#d9d5cb', '#c9c6bd'] }], ['갤럭시 블랙', '#14131c', '#ea4f9c', null, null, 'metal']], src: P + 'evasion',
    },
    'Evasion Lite': {
      tubes: [28.6, 34.9, 28.6, 46, 21, 16], crown: 'carbon', bend: 1, font: HAND, ttFont: HAND, dt: 'Crust', tt: 'Evasion Lite', guides: null,
      colors: [['블루 / 화이트 스플래터', '#1f5fd0', '#d3a640', null, 'speckle', 'gloss', { fade: ['#eef0f2', '#1f5fd0', 0.36, 0.66], dots: ['#7f9fe0', '#4f7fd8'], tt: '#d8405a' }]], src: P + 'evasion-lite',
    },
    'Evasion Trail 140': {
      tubes: [28.6, 34.9, 31.8, 38, 21, 16], rocker: true, yoke: true, dt: 'EVASION TRAIL 140',
      colors: [['옐로', '#f3cb0c', '#f07a1e', '#1c1c1c']], src: P + 'evasion-trail',
    },
    'Romanceür': {
      tubes: [28.6, 31.8, 28.6, 36, 19, 14.5], lugs: true, dt: 'ROMANCEÜR', font: COND,
      colors: [['루트비어', '#6b2417', '#f3b63c', '#1c1c1c', null, 'metal', { head: '#b7dfd2' }], ['애틀랜틱 새먼', '#e79a90', '#f3e3c0', '#1c1c1c'], ['울트라바이올렛', '#4b3a9c', '#f3b63c', '#1c1c1c', null, 'metal']], src: P + 'a-romantic-tale-the-romanceur',
    },
    'Scapegoat': {
      tubes: [31.8, 34.9, 34.9, 40, 22, 17], crown: 'seg', bend: 1, rocker: true, yoke: true, badge: false,
      colors: [['매킨토시 탄 (P453)', '#cbb884', '#e79bb0', '#6d5a9a'], ['퍼플 / 핑크', '#3c1675', '#f2d9a0', '#e8579c', null, 'metal', { forkFade: ['#3c1675', '#f03f98'] }]], src: P + 'scapegoat',
    },
    'Stupid Tourist': {
      tubes: [28.6, 34.9, 28.6, 38, 20, 14.5], crown: 'uni', bend: 1, badge: false, font: FAT, ttFont: FAT, tt: 'TOURIST',
      colors: [['파스텔 스페클 화이트', '#f1f1f3', '#161616', null, 'speckle', 'gloss', { dots: ['#a9cbe8', '#e8bcd0', '#bfe0c4', '#c9bfe6'] }]], src: P + 'stupid-tourist-description-details-photos',
    },
    'Wombat': {
      tubes: [28.6, 34.9, 28.6, 38, 20, 15.5], crown: 'seg', bend: 1, brake: 'rim', tt: 'WOMBAT', guides: null,
      colors: [['시폼 그린', '#a8d98a', '#f0932b', null], ['메탈릭 탠저린', '#f08a12', '#2fb08a', null, null, 'metal'], ['HRC 레드', '#c92216', '#d9a23c', null]], src: P + 'wombat',
    },
    'Desert Brat': {
      tubes: [35, 44, 35, 42, 24, 18], taper: 52, crown: 'uni', bend: 1, badge: false, guides: null, dt: 'DESERT BRAT',
      colors: [['블랙 / 카키 크래클', '#121212', '#f0e8d6', null, 'crackle', 'gloss', { dots: ['#d9cdb4'] }]], src: P + 'desert-brat',
    },
    'Dakar': {
      tubes: [31.8, 38, 34.9, 40, 21, 15.9], taper: 50, crown: 'susp', badge: false, font: FAT, guides: null,
      colors: [['옐로', '#f7ca1a', '#7a5cb4', null]], src: P + 'crust-bikes-dakar',
    },
    'Florida Man': {
      tubes: [28.6, 31.8, 28.6, 38, 19, 14.5], brake: 'rim', font: HAND, ttFont: HAND, dt: 'Crust', tt: 'Florida Man', guides: null,
      colors: [['핑크 / 블루 페이드', '#e86aa6', '#2f5fd0', null, null, 'gloss', { fade: ['#2f86d8', '#e86aa6', 0.2, 0.75], tt: '#1d4fa8' }], ['매트 로', '#5a5550', '#46a6e6', null, null, 'matte']], src: P + 'florida-man',
    },
    "Nor'Easter": {
      tubes: [28.6, 31.8, 28.6, 36, 19, 14.5], lugs: true, tt: "NOR'EASTER", ttFont: COND, dt: 'CRUST',
      colors: [['터콰이즈', '#5fd0c8', '#d8402c', '#1c1c1c', null, 'gloss', { head: '#cfaee0' }], ['파스텔 오렌지', '#f5b07c', '#d8402c', '#1c1c1c', null, 'gloss', { head: '#ece0a6' }]], src: P + 'noreaster',
    },
    'Derecho': {
      tubes: [28.6, 34.9, 28.6, 38, 21, 16], crown: 'seg', bend: 1, rocker: true, yoke: true, badge: false, font: SERIF, ttFont: SERIF, tt: 'DERECHO',
      colors: [['포레스트 그린', '#6d8a1c', '#ecc93a', null], ['페일 옐로', '#edd294', '#b3add8', null]], src: P + 'derecho-1',
    },
    'Lightning Bolt': {
      tubes: [28.6, 31.8, 28.6, 36, 19, 14.5], crown: 'lug', bend: 0.6, brake: 'rim', font: SERIF, ttFont: SERIF, tt: 'Lightning Bolt', guides: null,
      colors: [['라이트 시 그린', '#76ced4', '#e6df92', '#3a5a5c'], ['라일락', '#9478d2', '#ecc040', '#3c2c60']], src: P + 'lightning-bolt-canti',
    },
    'EPO': {
      tubes: [28.6, 35, 31.8, 37, 20, 14], taper: 48, crown: 'carbon', bend: 1, badge: false, font: FAT, guides: null,
      colors: [['실버 플레이크 블랙', '#101012', '#d92a6b', null, null, 'metal', { fork: '#2b2c2f' }]], src: P + 'epo',
    },
    'Malocchio': {
      tubes: [28.6, 31.8, 28.6, 36, 18, 13], lugs: true, crown: 'lug', bend: 0.6, brake: 'rim', badge: false, font: SERIF, dt: 'MALOCCHIO', guides: null,
      colors: [['블랙', '#0d0d0f', '#d9452c', '#c9a03c']], src: P + 'malocchio',
    },
  },
};
export const lookOf = (brand, model) => { const b = LOOKS[brand]; return b ? { ...(b._ || {}), ...(b[model] || {}) } : null; };
