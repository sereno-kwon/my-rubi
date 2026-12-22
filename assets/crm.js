// My Rubi 고객관리
// 고객 구매 건을 상담 10단계로 관리하고, 고객문의·구매진행중·구매완료 세 층위로 묶어 숫자로 보여줌
// 저장: 로그인하면 Index 스프레드시트의 '고객'·'고객로그' 탭 (Apps Script Code.gs 의 crm 동작), 로그인을 켜기 전에는 이 브라우저
// 마일리지: 고객별 적립·사용 내역과 잔액 (시트 '적립금' 탭, Code.gs 의 point 동작). 잔액은 고객 이름(띄어쓰기 무시)으로 묶음
//   다 받은 계약 견적은 '적립 예정'으로 보이고 한 번 눌러 적립. 견적 지불 현황의 '마일리지' 결제는 사용으로 자동 기록됨
// 갤러리(2026-11-17): 고객 건 상세의 '갤러리' 탭. 출고 자전거 사진을 올리고(원본 + 가로 800px 미리보기, 구글 드라이브),
//   포털 공개로 둔 사진은 고객이 portal.rubiworkshop.com 에서 보고 원본을 내려받음 (Code.gs 의 gallery 동작)
// 매주 쓰던 주간 보고 텍스트를 붙여넣으면 고객별로 나눠 단계를 추정하고, 반대로 지금 데이터를 주간 보고 형식으로 뽑아냄
// 전화번호(2026-12-21): 고객 건마다 전화번호. 고객명은 비워 둘 수 있고(이름을 알려주지 않은 문의) 화면에는 '이름 미확인'으로 보임.
//   같은 고객은 이름(띄어쓰기 무시)이나 전화번호로 알아봄. 나중에 이름을 알게 되면 같은 번호의 이름 미확인 건에도 한 번에 채움.
//   마일리지·고객 포털은 이름으로 묶으므로 이름 미확인 건에서는 쓰지 않음
// 취소 처리(2026-12-22): 취소 접수, 환불·증빙·마일리지·견적·포털 정리 단계, 철회 (시트 '취소' 탭, Code.gs 의 cancel 동작). 현황은 #customers/cancel
// 고객 정보는 서버(시트)에만 있음. 이 파일이 올라가는 GitHub 리포지토리는 공개라서 고객 이름을 코드에 적지 않음
(() => {
'use strict';

const MR = window.MR, CFG = window.MYRUBI_CONFIG || {};
const K_LOCAL = 'myrubi.crm', K_CACHE_BASE = 'myrubi.crm.cache', K_UI = 'myrubi.crm.ui';
const K_CACHE = () => K_CACHE_BASE + '.' + ((MR && MR.user().email) || '');
const POLL_MS = 120000;
const ALL = '*';

// 상담 10단계 + 종료. Code.gs 의 CRM_STAGES 와 같게
const STAGES = ['문의', '상담', '견적', '계약금', '예약금', '발주', '입고', '조립', '출고', '루비케어'];
const END = '종료';           // 시트에는 '종료'로 저장하고 화면에는 '취소'로 보임 (취소·보류된 건)
const stName = st => st === END ? '취소' : st;
const ALL_STAGES = STAGES.concat(END);
const TIERS = [
  { key: 'inq',  name: '고객문의',   stages: ['문의', '상담', '견적'],                hint: '문의 · 상담 · 견적' },
  { key: 'buy',  name: '구매진행중', stages: ['계약금', '예약금', '발주', '입고', '조립'], hint: '계약금 ~ 조립' },
  { key: 'done', name: '구매완료',   stages: ['출고', '루비케어'],                   hint: '출고 · 루비케어' },
];
const GROUPS = ['개별 아카이브', '루비 브랜드', '컴포넌트 및 기타 브랜드'];
const GROUP_SHORT = { '개별 아카이브': '개별 아카이브', '루비 브랜드': '루비 브랜드', '컴포넌트 및 기타 브랜드': '컴포넌트 및 기타' };
const DONE_DAYS = 60;   // 구매완료 목록에는 단계가 바뀐 지 이 날수 안의 건만 (나머지는 '이전 건 보기')

// ─────────── 도우미 ───────────
const ls = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} },
};
const readJson = (k, d) => { try { return JSON.parse(ls.get(k)) || d; } catch (e) { return d; } };
const esc = t => String(t == null ? '' : t).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pad = n => String(n).padStart(2, '0');
const ymd = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const stamp = () => { const d = new Date(); return `${ymd(d)} ${pad(d.getHours())}:${pad(d.getMinutes())}`; };
const fmtDay = s => { const m = String(s || '').match(/^\d{4}-(\d{2})-(\d{2})/); return m ? `${+m[1]}/${+m[2]}` : ''; };
const won = v => { const n = +String(v || '').replace(/[^\d]/g, ''); if (!n) return ''; return n % 10000 === 0 ? (n / 10000).toLocaleString('ko-KR') + '만원' : n.toLocaleString('ko-KR') + '원'; };
const normName = s => String(s || '').replace(/\s+/g, '');
const digits = s => String(s || '').replace(/[^\d]/g, '');
/** 전화번호를 010-1234-5678 꼴로 (Code.gs 의 crmPhone_ 과 같게). 국제번호(+)나 모르는 꼴은 적은 그대로 */
function fmtPhone(s) {
  const raw = String(s || '').replace(/\s+/g, ' ').trim().slice(0, 30);
  if (!raw || /^\+/.test(raw)) return raw;
  const d = digits(raw);
  if (!d) return '';
  if (d.length === 8 && /^1[5-9]/.test(d)) return d.slice(0, 4) + '-' + d.slice(4);
  if (/^02/.test(d)) {
    if (d.length === 9) return '02-' + d.slice(2, 5) + '-' + d.slice(5);
    if (d.length === 10) return '02-' + d.slice(2, 6) + '-' + d.slice(6);
  } else if (/^0/.test(d)) {
    if (d.length === 10) return d.slice(0, 3) + '-' + d.slice(3, 6) + '-' + d.slice(6);
    if (d.length === 11) return d.slice(0, 3) + '-' + d.slice(3, 7) + '-' + d.slice(7);
  }
  return d;
}
const NO_NAME = '이름 미확인';
const NO_NAME_RE = /^(이름\s*미확인|미확인|익명|무명)/;
const PHONE_RE = /^\+?[\d\s\-().]{8,20}$/;
const tail4 = p => digits(p).slice(-4);
/** 화면에 쓸 고객 이름. 이름이 없으면 '이름 미확인' */
const nameOf = c => (c && c.name) || NO_NAME;
/** 이름 칸 HTML. 이름이 없으면 흐리게 '이름 미확인' (+ 전화번호 뒷자리) */
const nameHtml = c => c.name ? esc(c.name) : `<span class="crm-noname">${NO_NAME}</span>`;
/** 한 사람을 가리키는 키: 이름 → 전화번호 → 건 ID */
const personKey = c => c.name ? 'n:' + normName(c.name) : digits(c.phone) ? 't:' + digits(c.phone) : 'c:' + c.id;
/** 같은 고객인지: 이름이 같거나(둘 다 있을 때) 전화번호가 같음 */
const samePerson = (a, b) => a.id !== b.id && ((a.name && b.name && normName(a.name) === normName(b.name)) || (digits(a.phone).length >= 7 && digits(a.phone) === digits(b.phone)));
const tierOf = st => { const t = TIERS.find(x => x.stages.includes(st)); return t ? t.key : 'end'; };
const stageIdx = st => STAGES.indexOf(st);
const shared = () => !!(MR && MR.loginEnabled() && MR.session());
const members = () => (CFG.MEMBERS || []).slice();
function me() {
  const u = MR ? MR.user() : null; if (!u) return '';
  const al = CFG.MEMBER_ALIASES || {};
  return al[u.email] || al[u.name] || u.name || '';
}

/** 주는 월요일에 시작. 'n월 n주차'는 그 주 목요일이 속한 달 기준 (11/2~11/8 → 11월 1주차) */
function weekOf(d) {
  const m = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  m.setDate(m.getDate() - ((m.getDay() + 6) % 7));
  const thu = new Date(m); thu.setDate(m.getDate() + 3);
  const end = new Date(m); end.setDate(m.getDate() + 6);
  return { start: ymd(m) + ' 00:00', from: ymd(m), to: ymd(end), label: `${thu.getFullYear()}년 ${thu.getMonth() + 1}월 ${Math.ceil(thu.getDate() / 7)}주차` };
}

// ─────────── 상태 ───────────
let customers = [];   // { id, name(비어 있으면 이름 미확인), phone, info, group, item, stage, memo, flag, owner, amount, stageAt, author, createdAt, updatedAt }
let logs = [];        // { id, cid, name, stage, memo, flag, by, at }
let points = [];      // 마일리지 내역 { id, name, cid, qid, type, amount(+적립 −사용), memo, date, expire, by, createdAt }
let ptArmed = '';     // 지우기를 한 번 누른 마일리지 줄
let gallery = [];     // 갤러리 사진 { id, cid, tid, name, caption, w, h, bytes, pub(Y/N), order, by, at } (서버 crm 응답에 함께 옴)
let quotes = [];      // 견적 요약 { id, no, cid, title, total, status, at } (견적 앱 assets/quote.js, 서버 crm 응답에 함께 옴)
let cancels = null;   // 취소 접수 목록. 서버가 예전 판이면 null (그때는 단계만 취소로 바꿈)
let cxEdit = false;   // 취소 접수·고치기 칸을 열었는지
let msg = '', busy = false, started = false, loaded = false;
let host = null, summaryEl = null, bound = false;
let view = 'list';    // list | detail | new | import | report | points
let cur = null;       // 보고 있는 고객 id
let dtab = 'info';    // 상세 화면 탭: info(건 정보) | gallery
let preset = null;    // 새 건 만들 때 미리 채울 값 (같은 고객 다른 건)
let draft = null;     // 붙여넣기에서 읽은 줄들
let pasted = '';
let dirty = false;    // 입력 칸을 고치는 중이면 새로 불러와도 다시 그리지 않음
const ui = Object.assign({ group: ALL, stage: '', q: '', old: false, end: false }, readJson(K_UI, {}));
const saveUi = () => ls.set(K_UI, JSON.stringify({ group: ui.group, old: ui.old }));

const byId = id => customers.find(c => c.id === id);
// 같은 분에 쌓인 기록은 시트에 들어간 순서로 (나중 줄이 위)
const logsOf = id => logs.map((l, i) => [l, i]).filter(([l]) => l.cid === id)
  .sort((a, b) => String(b[0].at).localeCompare(String(a[0].at)) || b[1] - a[1]).map(x => x[0]);

// ─────────── 마일리지 ───────────
const POINT_TYPES = ['적립', '사용', '조정', '소멸'];
const POINT_RATE = (CFG.QUOTE && CFG.QUOTE.POINT_RATE != null) ? +CFG.QUOTE.POINT_RATE : 0.05;
const wonFull = v => (Math.round(+v || 0)).toLocaleString('ko-KR') + '원';
const signed = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(Math.round(v)).toLocaleString('ko-KR');
const pointsOf = name => points.filter(p => normName(p.name) === normName(name))
  .sort((a, b) => String(b.date).localeCompare(String(a.date)) || String(b.createdAt).localeCompare(String(a.createdAt)));
const balanceOf = name => pointsOf(name).reduce((m, p) => m + (+p.amount || 0), 0);
/** 적립 예정: 계약 상태로 다 받은(지불 ≥ 견적 금액) 견적 중 아직 적립 줄이 없는 것 */
function pendingPoints(name) {
  const done = new Set(points.filter(p => p.type === '적립' && p.qid).map(p => p.qid));
  return quotes.filter(q => q.status === '계약' && +q.total > 0 && +q.paid >= +q.total && !done.has(q.id)).map(q => {
    const c = byId(q.cid);
    return c ? { q, c, amount: Math.round(+q.total * POINT_RATE) } : null;
  }).filter(x => x && x.amount > 0 && x.c.name && (!name || normName(x.c.name) === normName(name)));
}
/** 고객(이름)별 마일리지 묶음 */
function pointPeople() {
  const m = {};
  points.forEach(p => {
    const k = normName(p.name);
    const o = m[k] || (m[k] = { name: p.name, earn: 0, use: 0, bal: 0, last: '', soon: 0 });
    const a = +p.amount || 0;
    o.bal += a; if (a > 0) o.earn += a; else o.use += -a;
    if (String(p.date) > o.last) o.last = String(p.date);
  });
  pendingPoints('').forEach(x => { const k = normName(x.c.name); (m[k] || (m[k] = { name: x.c.name, earn: 0, use: 0, bal: 0, last: '' })).pending = ((m[k].pending || 0) + x.amount); });
  return Object.values(m);
}

// ─────────── 계산 ───────────
/** 이번 주 시작 시점의 단계 (그 전 기록이 없으면 null = 이번 주에 새로 들어온 건) */
function stageAtWeekStart(c, wk) {
  if (String(c.createdAt) >= wk.start) return null;
  const before = logs.filter(l => l.cid === c.id && String(l.at) < wk.start).sort((a, b) => String(a.at).localeCompare(String(b.at)));
  return before.length ? before[before.length - 1].stage : c.stage;   // 기록이 없던 예전 건은 그대로였다고 봄
}

function stats() {
  const wk = weekOf(new Date());
  const live = customers.filter(c => c.stage !== END);
  const tier = {}, entered = {};
  TIERS.forEach(t => { tier[t.key] = 0; entered[t.key] = 0; });
  let fresh = 0, moved = 0;
  live.forEach(c => {
    const k = tierOf(c.stage); tier[k]++;
    const s0 = stageAtWeekStart(c, wk);
    if (s0 == null) fresh++;
    else if (s0 !== c.stage) moved++;
    if (s0 == null || tierOf(s0) !== k) entered[k]++;
  });
  const stage = {}; STAGES.forEach(s => stage[s] = 0);
  live.forEach(c => stage[c.stage]++);
  const flagged = live.filter(c => c.flag && tierOf(c.stage) !== 'done').length;
  const deposit = live.filter(c => tierOf(c.stage) === 'buy').reduce((m, c) => m + (+c.amount || 0), 0);
  const people = new Set(live.map(personKey)).size;
  // 취소: 이번 주에 취소로 옮긴 건은 stageAt 으로 셈
  const gone = customers.filter(c => c.stage === END);
  tier.end = gone.length; entered.end = gone.filter(c => String(c.stageAt || '') >= wk.start).length;
  return { wk, tier, entered, stage, flagged, deposit, fresh, moved, total: live.length, people, ended: customers.length - live.length };
}

function matches(c) {
  if (ui.group !== ALL && c.group !== ui.group) return false;
  if (ui.stage && c.stage !== ui.stage) return false;
  const q = ui.q.trim().toLowerCase();
  if (!q) return true;
  // 전화번호는 숫자만 맞춰 봄 (01012345678, 1234 모두 찾음)
  const qd = digits(q);
  if ([nameOf(c), c.phone, c.info, c.item, c.memo, c.flag, c.owner].join(' ').toLowerCase().includes(q)) return true;
  if (qd.length >= 3 && qd.length === q.replace(/[\s\-]/g, '').length && digits(c.phone).includes(qd)) return true;
  return false;
}
const byStage = (a, b) => (stageIdx(b.stage) - stageIdx(a.stage)) || String(b.updatedAt || b.createdAt).localeCompare(String(a.updatedAt || a.createdAt));
const recentDone = c => { const t = Date.parse(String(c.stageAt || c.updatedAt || c.createdAt).replace(' ', 'T')); return !t || Date.now() - t < DONE_DAYS * 864e5; };

// ─────────── 화면 ───────────
function syncHash() {
  if (!host) return;
  try { history.replaceState(null, '', '#customers' + (view === 'detail' && cur ? '/' + encodeURIComponent(cur) + (dtab === 'gallery' ? '/gallery' : '') : view === 'points' ? '/points' : view === 'cancel' ? '/cancel' : '')); } catch (e) {}
}

function render() {
  renderSummary();
  if (!host) return;
  if (view === 'detail' && !byId(cur) && loaded && !busy) { view = 'list'; cur = null; }
  syncHash();
  const body = view === 'detail' ? detailHtml(byId(cur)) : view === 'new' ? formPage(null) : view === 'import' ? importHtml() : view === 'report' ? reportHtml() : view === 'points' ? pointsPage() : view === 'cancel' ? cxPage() : listHtml();
  const foot = msg ? `<p class="ck-msg err" role="status">${esc(msg)}</p>` : busy ? '<p class="ck-msg">저장하는 중</p>' : !shared() ? '<p class="ck-msg">이 브라우저에만 저장됩니다</p>' : '';
  const keep = host.querySelector('.ck-body'); const top = keep ? keep.scrollTop : 0;
  host.innerHTML = `<div class="ck crm"><div class="ck-body">${body}</div>${foot}</div>`;
  if (view === 'list') host.querySelector('.ck-body').scrollTop = top;
}

function listHtml() {
  const s = stats();
  const metric = t => `<button class="crm-m t-${t.key}" data-tier="${t.key}">
      <span class="lb">${t.name}</span><span class="v">${s.tier[t.key]}</span>
      <span class="sub">${s.entered[t.key] ? `이번 주 +${s.entered[t.key]}` : esc(t.hint)}</span></button>`;
  // 취소는 고객문의 바로 옆에. 진행 단계가 아니라서 아래 단계 줄에는 넣지 않음
  const metrics = `<div class="crm-ms">${[TIERS[0], { key: 'end', name: '취소', hint: cxOpen().length ? `처리 중 ${cxOpen().length}` : '취소 · 보류' }, ...TIERS.slice(1)].map(metric).join('')}
    <button class="crm-m${s.flagged ? ' warn' : ''}" data-flag><span class="lb">확인 필요</span><span class="v">${s.flagged}</span><span class="sub">지연 · 사양 미정</span></button></div>`;

  // 세 층위(고객문의·구매진행중·구매완료)를 색으로 나눔. 색은 text.css 의 --tc (t-inq·t-buy·t-done)
  const strip = `<div class="crm-strip" role="group" aria-label="단계로 거르기">${TIERS.map(t =>
    `<div class="crm-tier t-${t.key}"><span class="crm-tn"><i aria-hidden="true"></i>${t.name}<em>${s.tier[t.key]}</em></span><div class="crm-tb">${t.stages.map(st => `<button data-stage="${esc(st)}" aria-pressed="${ui.stage === st}"${s.stage[st] ? '' : ' class="zero"'}><b>${s.stage[st]}</b>${esc(st)}</button>`).join('')}</div></div>`).join('')}</div>`;

  const groupCount = g => customers.filter(c => c.stage !== END && (g === ALL || c.group === g)).length;
  const tabs = `<div class="ck-tabs crm-tabs" role="tablist" aria-label="구분">${[ALL].concat(GROUPS).map(g =>
    `<button class="ck-tab" role="tab" data-group="${esc(g)}" aria-selected="${ui.group === g}"><span class="nm">${g === ALL ? '전체' : esc(GROUP_SHORT[g])}</span><span class="ct">${groupCount(g)}</span></button>`).join('')}
    <label class="crm-q"><input name="q" value="${esc(ui.q)}" placeholder="이름·전화번호·모델·내용 찾기" aria-label="고객 찾기" autocomplete="off"></label></div>`;

  const week = `<div class="crm-week">
    <div><h2>${esc(s.wk.label)}</h2><p>${fmtDay(s.wk.from)}~${fmtDay(s.wk.to)}<i class="dot">·</i>${s.people}명 ${s.total}건<i class="dot">·</i>이번 주 새 건 ${s.fresh}<i class="dot">·</i>단계 이동 ${s.moved}${s.deposit ? `<i class="dot">·</i>진행중 계약금 ${won(s.deposit)}` : ''}</p></div>
    <div class="crm-acts"><button class="pj-btn" data-go="points">마일리지${pendingPoints('').length ? ` <i class="crm-badge">적립 예정 ${pendingPoints('').length}</i>` : ''}</button><button class="pj-btn" data-go="import">주간 보고 붙여넣기</button><button class="pj-btn" data-go="report">주간 보고 만들기</button><button class="pj-btn pri" data-go="new">+ 고객</button></div>
  </div>`;

  const filt = ui.stage || ui.q || ui.group !== ALL;
  const secs = TIERS.map(t => {
    let list = customers.filter(c => tierOf(c.stage) === t.key && matches(c)).sort(byStage);
    let more = '';
    if (t.key === 'done' && !ui.old && !ui.stage && !ui.q) {
      const old = list.filter(c => !recentDone(c));
      if (old.length) { list = list.filter(recentDone); more = `<button class="crm-more" data-old>${DONE_DAYS}일 지난 구매완료 ${old.length}건 보기</button>`; }
    }
    if (ui.stage && !t.stages.includes(ui.stage)) return '';
    return `<section class="ck-group t-${t.key}"><h2 class="sec-h ko"><span>${t.name}<small>${esc(t.hint)}</small></span><span class="n">${list.length}</span></h2>
      ${list.length ? `<ol class="crm-rows">${list.map(rowHtml).join('')}</ol>` : `<p class="ck-none">${filt ? '조건에 맞는 고객이 없습니다.' : '해당 고객이 없습니다.'}</p>`}${more}</section>`;
  }).join('');
  const ended = customers.filter(c => c.stage === END && matches(c)).sort(byStage);
  const endSec = !ui.stage ? `<section class="ck-group crm-end t-end"><h2 class="sec-h ko"><span>취소<small>취소 · 보류</small></span><span class="n">${ended.length}</span></h2>
    ${cxReady() ? `<button class="pj-btn cx-go" data-go="cancel">취소 처리 현황${cxOpen().length ? ` <i class="crm-badge">처리 중 ${cxOpen().length}</i>` : ''}</button>` : ''}
    ${!ended.length ? `<p class="ck-none">${filt ? '조건에 맞는 고객이 없습니다.' : '취소된 건이 없습니다.'}</p>` : ui.end || ui.q ? `<ol class="crm-rows">${ended.map(rowHtml).join('')}</ol>` : '<button class="crm-more" data-end>취소된 건 보기</button>'}</section>` : '';

  const empty = loaded && !customers.length ? `<div class="crm-empty"><p>아직 고객이 없습니다. 매주 쓰던 주간 보고를 붙여넣으면 고객별로 나눠 한 번에 들어갑니다.</p><button class="pj-btn pri" data-go="import">주간 보고 붙여넣기</button></div>` : '';
  const loading = !loaded && !customers.length ? '<p class="ck-none">고객 목록을 불러오는 중입니다.</p>' : '';
  return `${week}${metrics}${strip}${tabs}${empty || loading || secs + endSec}`;
}

function rowHtml(c) {
  const t = tierOf(c.stage);
  const when = fmtDay(c.updatedAt || c.createdAt);
  return `<li><button class="crm-row t-${t}" data-open="${esc(c.id)}">
    <span class="st">${esc(stName(c.stage))}</span>
    <span class="mn"><span class="nm">${nameHtml(c)}${c.info || (!c.name && c.phone) ? `<small>${esc([!c.name && c.phone, c.info].filter(Boolean).join(' · '))}</small>` : ''}</span>
      ${c.item ? `<span class="it">${esc(c.item)}</span>` : ''}
      ${c.memo ? `<span class="me">${esc(c.memo)}</span>` : ''}${cxLine(c)}</span>
    <span class="rt">${c.flag ? `<span class="fl">${esc(c.flag)}</span>` : ''}<span class="ow">${esc([galleryOf(c.id).length ? '사진 ' + galleryOf(c.id).length : '', c.owner, when].filter(Boolean).join(' · '))}</span></span>
  </button></li>`;
}

// ─── 고객 한 건 ───
function stepper(c) {
  return `<div class="crm-steps" role="group" aria-label="단계 (누르면 바로 저장)">${TIERS.map(t =>
    `<div class="crm-tier t-${t.key}">${t.stages.map(st => {
      const i = stageIdx(st), ci = stageIdx(c.stage);
      return `<button type="button" data-step="${esc(st)}" class="${st === c.stage ? 'on' : ci >= 0 && i < ci ? 'past' : ''}"${busy ? ' disabled' : ''}>${esc(st)}</button>`;
    }).join('')}</div>`).join('')}<div class="crm-tier t-end"><button type="button" data-step="${END}" class="${c.stage === END ? 'on' : ''}"${busy ? ' disabled' : ''}>취소</button></div></div>`;
}

function formHtml(c) {
  const v = c || Object.assign({ name: '', phone: '', info: '', group: ui.group !== ALL ? ui.group : GROUPS[0], item: '', stage: '문의', memo: '', flag: '', owner: me(), amount: '' }, preset || {});
  const opt = (list, sel, blank) => (blank != null ? `<option value="">${blank}</option>` : '') + list.map(x => `<option value="${esc(x)}"${x === sel ? ' selected' : ''}>${esc(stName(x))}</option>`).join('');
  const ms = members(); if (v.owner && !ms.includes(v.owner)) ms.push(v.owner);
  return `<form class="pj-form crm-form" autocomplete="off">
    <label><span>고객명</span><input name="name" value="${esc(v.name)}" maxlength="40" placeholder="모르면 비워 두기 (이름 미확인)"></label>
    <label><span>전화번호</span><input name="phone" type="tel" value="${esc(v.phone || '')}" maxlength="30" placeholder="010-0000-0000" inputmode="tel" autocomplete="off"></label>
    <label><span>고객 정보 (소속·관계)</span><input name="info" value="${esc(v.info)}" maxlength="100" placeholder="지인 소개, 소속, 채널톡 닉네임"></label>
    <p class="crm-dup wide" data-dup hidden></p>
    <label><span>구분</span><select name="group">${opt(GROUPS, v.group)}</select></label>
    <label><span>단계</span><select name="stage">${opt(ALL_STAGES, v.stage)}</select></label>
    <label class="wide"><span>브랜드·모델</span><input name="item" value="${esc(v.item)}" maxlength="120" placeholder="몰튼 SST 와이드 실버그레이"></label>
    <label class="wide"><span>현재 상황</span><textarea name="memo" rows="4" maxlength="2000">${esc(v.memo)}</textarea></label>
    <label><span>확인 필요</span><input name="flag" value="${esc(v.flag)}" maxlength="60" placeholder="출고 지연, 사양 미정"></label>
    <label><span>담당</span><select name="owner">${opt(ms, v.owner, '없음')}</select></label>
    <label><span>계약금 (원)</span><input name="amount" value="${esc(v.amount ? (+v.amount).toLocaleString('ko-KR') : '')}" inputmode="numeric" placeholder="숫자만"></label>
    <div class="pj-fbtn"><button type="submit" class="pri"${busy ? ' disabled' : ''}>${c ? '저장' : '넣기'}</button><button type="button" data-go="list">${c ? '목록으로' : '취소'}</button>
      ${c ? '<button type="button" data-sibling>이 고객의 다른 건 추가</button><button type="button" class="danger" data-del>지우기</button>' : ''}</div>
  </form>`;
}

function formPage() {
  return `<div class="pj-head"><button class="pj-back" data-go="list"><span aria-hidden="true">←</span> 고객 목록</button>
    <div class="pj-ttl"><h2>${preset && (preset.name || preset.phone) ? esc(nameOf(preset)) + ' · 새 건' : '새 고객'}</h2></div></div>${formHtml(null)}`;
}

function detailHtml(c) {
  if (!c) return '<p class="ck-none">고객을 불러오는 중입니다.</p>';
  const tier = TIERS.find(t => t.key === tierOf(c.stage));
  const others = customers.filter(x => samePerson(c, x));
  const bal = c.name ? balanceOf(c.name) : 0;
  const tel = c.phone ? `<a class="crm-tel" href="tel:${esc(c.phone.replace(/[^\d+]/g, ''))}">${esc(c.phone)}</a><i class="dot">·</i>` : '';
  const meta = [c.group, tier ? tier.name : '취소', c.stageAt ? `${fmtDay(c.stageAt)}부터 ${stName(c.stage)}` : '', c.amount ? '계약금 ' + won(c.amount) : '', bal ? '마일리지 ' + wonFull(bal) : '', c.owner ? '담당 ' + c.owner : '']
    .filter(Boolean).map(esc).join('<i class="dot">·</i>');
  const hist = logsOf(c.id);
  const histHtml = hist.length ? `<ol class="crm-log">${hist.map((l, i) => {
    const prev = hist[i + 1];
    const moved = prev && prev.stage !== l.stage ? `${esc(stName(prev.stage))} → ${esc(stName(l.stage))}` : esc(stName(l.stage));
    return `<li><span class="at">${esc(fmtDay(l.at))}<small>${esc(String(l.at).slice(11, 16))}</small></span><span class="st">${moved}</span>
      <span class="tx">${esc(l.memo)}${l.flag ? `<span class="fl">${esc(l.flag)}</span>` : ''}</span><span class="by">${esc(l.by)}</span></li>`;
  }).join('')}</ol>` : '<p class="ck-none">아직 기록이 없습니다. 단계나 현재 상황을 바꾸면 여기에 쌓입니다.</p>';
  return `<div class="pj-head">
    <button class="pj-back" data-go="list"><span aria-hidden="true">←</span> 고객 목록</button>
    <div class="pj-ttl"><h2>${nameHtml(c)}${c.info ? `<small>${esc(c.info)}</small>` : ''}</h2></div>
    <p class="pj-meta">${tel}${meta}</p>
    ${c.name ? '' : `<p class="crm-nohint">이름을 알려주지 않은 고객입니다. 이름을 알게 되면 고객명 칸에 적고 저장해 주세요.${c.phone ? ' 같은 전화번호의 이름 미확인 건에도 함께 적을 수 있습니다.' : ' 전화번호를 적어 두면 다음 문의 때 같은 고객으로 묶입니다.'}</p>`}
    ${c.item ? `<p class="crm-item">${esc(c.item)}</p>` : ''}
    ${others.length ? `<p class="crm-others">같은 고객의 다른 건 ${others.map(o => `<button data-open="${esc(o.id)}">${!c.name && o.name ? esc(o.name) + ' · ' : ''}${esc(o.item || stName(o.stage))} · ${esc(stName(o.stage))}</button>`).join('')}</p>` : ''}
  </div>
  ${detailTabs(c)}
  ${dtab === 'gallery' ? galleryHtml(c) : `${stepper(c)}
  ${c.stage === END || cxEdit ? cxHtml(c) + formHtml(c) : formHtml(c) + cxHtml(c)}
  ${pointsHtml(c)}
  ${quotesHtml(c)}
  <section class="ck-group"><h2 class="sec-h ko"><span>기록<small>단계, 현재 상황, 확인 필요가 바뀔 때마다 남습니다</small></span><span class="n">${hist.length || ''}</span></h2>${histHtml}</section>`}`;
}

function detailTabs(c) {
  const n = galleryOf(c.id).length;
  return `<div class="ck-tabs crm-dtabs" role="tablist" aria-label="고객 건">
    <button class="ck-tab" role="tab" data-dtab="info" aria-selected="${dtab !== 'gallery'}"><span class="nm">건 정보</span></button>
    <button class="ck-tab" role="tab" data-dtab="gallery" aria-selected="${dtab === 'gallery'}"><span class="nm">갤러리</span><span class="ct">${n || ''}</span></button></div>`;
}

// ─────────── 갤러리 ───────────
// 사진은 고객 건(cid)마다. 원본은 그대로 드라이브에, 미리보기(가로 800px JPEG)는 브라우저가 만들어 함께 올림
// 포털 공개(Y) 사진만 고객 포털에 보임 (고객 포털에 견적을 공개하고 고객코드를 발급한 같은 이름의 고객)
const GAL_MAX_BYTES = 20 * 1024 * 1024;
const GAL_THUMB_W = 800;
const GAL_BATCH = 12;   // Code.gs 의 GAL_BATCH 와 같게
const galSort = (a, b) => (+a.order || 0) - (+b.order || 0) || String(a.at).localeCompare(String(b.at));
const galleryOf = cid => gallery.filter(g => g.cid === cid).sort(galSort);
const gThumbs = new Map();   // 사진 ID → 미리보기 data URL ('' 이면 못 불러옴)
const gWait = new Set();
let galBusy = '', galMsg = '', gViewer = null;
const fmtBytes = n => { n = +n || 0; return n >= 1048576 ? (n / 1048576).toFixed(1) + 'MB' : n ? Math.max(1, Math.round(n / 1024)) + 'KB' : ''; };

function galleryHtml(c) {
  if (!shared()) return '<p class="ck-none">갤러리는 회사 구글 계정으로 로그인해야 쓸 수 있습니다.</p>';
  const list = galleryOf(c.id);
  const pubN = list.filter(g => g.pub === 'Y').length;
  setTimeout(() => loadGalThumbs(c.id), 0);
  const cells = list.map((g, i) => {
    const t = gThumbs.get(g.id);
    const pic = t ? `<img src="${esc(t)}" alt="${esc(g.caption || g.name)}" loading="lazy">` : `<span class="ph">${t === '' ? '미리보기 없음' : '불러오는 중'}</span>`;
    return `<li class="pj-img gal-img${g.pub === 'Y' ? '' : ' hid'}">
      <button class="th" data-gview="${esc(g.id)}" data-gth="${esc(g.id)}" title="크게 보기">${pic}</button>
      <input class="gal-cap" data-gcap="${esc(g.id)}" value="${esc(g.caption)}" placeholder="설명 (고객에게 보임)" maxlength="200" aria-label="사진 설명">
      <span class="by" title="${esc(g.name)}">${esc([g.w && g.h ? `${g.w}×${g.h}` : '', fmtBytes(g.bytes), g.by, fmtDay(g.at)].filter(Boolean).join(' · '))}</span>
      <span class="ac">
        <label class="gal-pub"><input type="checkbox" data-gpub="${esc(g.id)}"${g.pub === 'Y' ? ' checked' : ''}${galBusy ? ' disabled' : ''}>포털 공개</label>
        <button data-gmove="${esc(g.id)}" data-dir="-1"${i === 0 || galBusy ? ' disabled' : ''} aria-label="앞으로">←</button>
        <button data-gmove="${esc(g.id)}" data-dir="1"${i === list.length - 1 || galBusy ? ' disabled' : ''} aria-label="뒤로">→</button>
        <button data-gdel="${esc(g.id)}" class="danger"${galBusy ? ' disabled' : ''}>지우기</button>
      </span>
    </li>`;
  }).join('');
  const box = gViewer ? `<div class="pj-viewer" data-gclose>
      <figure><img src="${esc(gViewer.url)}" alt="${esc(gViewer.name)}">
      <figcaption><span>${esc(gViewer.caption || gViewer.name)}${gViewer.full ? '' : ' · 원본을 불러오는 중'}</span>${gViewer.full ? `<a class="pj-btn" href="${esc(gViewer.url)}" download="${esc(gViewer.name)}">원본 내려받기</a>` : ''}<button class="pj-btn" data-gclose>닫기</button></figcaption></figure>
    </div>` : '';
  return `<section class="ck-group pj-imgs gal" data-gdrop>
    <h2 class="sec-h ko"><span>갤러리<small>출고 자전거 사진. 여기로 끌어다 놓아도 올라갑니다</small></span><span class="n">${list.length ? `공개 ${pubN} / ${list.length}` : ''}</span></h2>
    <p class="gal-hint">포털 공개로 둔 사진은 고객이 portal.rubiworkshop.com 에서 고객코드로 들어와 보고 원본을 내려받습니다. 고객 포털에 견적을 공개하고 고객코드를 발급한 같은 이름의 고객에게만 보입니다.</p>
    ${list.length ? `<ul class="pj-igrid gal-grid">${cells}</ul>` : '<p class="ck-none">아직 올린 사진이 없습니다. 스튜디오에서 루비 톤으로 맞춘 사진을 올리면 고객에게 그대로 전달됩니다.</p>'}
    <div class="pj-iup">
      <label class="pj-btn pri${galBusy ? ' off' : ''}">사진 올리기<input type="file" name="gup" accept="image/jpeg,image/png,image/webp,image/heic,image/heif" multiple hidden${galBusy ? ' disabled' : ''}></label>
      ${list.length > 1 ? `<button class="pj-btn" data-gpuball="1"${galBusy || pubN === list.length ? ' disabled' : ''}>모두 공개</button><button class="pj-btn" data-gpuball="0"${galBusy || !pubN ? ' disabled' : ''}>모두 숨기기</button>` : ''}
      ${galBusy ? `<span class="st">${esc(galBusy)}</span>` : galMsg ? `<span class="st err">${esc(galMsg)}</span>` : '<span class="st">한 장 20MB까지 · 원본 화질 그대로 저장</span>'}
    </div>
    ${box}
  </section>`;
}

/** 미리보기는 12장씩 불러와서, 화면 전체를 다시 그리지 않고 그 칸만 바꿈 (설명을 적는 중에도 끊기지 않게) */
function loadGalThumbs(cid) {
  const need = galleryOf(cid).map(g => g.id).filter(id => !gThumbs.has(id) && !gWait.has(id)).slice(0, GAL_BATCH);
  if (!need.length) return;
  need.forEach(id => gWait.add(id));
  MR.get({ action: 'gallery', op: 'thumbs', cid, ids: need.join(',') })
    .then(j => { need.forEach(id => gThumbs.set(id, (j.thumbs || {})[id] || '')); })
    .catch(e => { need.forEach(id => gThumbs.set(id, '')); galMsg = /unknown action/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 갤러리를 쓸 수 있습니다' : '미리보기를 불러오지 못했습니다. ' + e.message; })
    .finally(() => {
      need.forEach(id => gWait.delete(id));
      if (!host) return;
      need.forEach(id => {
        const el = host.querySelector(`[data-gth="${CSS.escape(id)}"]`); if (!el) return;
        const t = gThumbs.get(id), g = gallery.find(x => x.id === id) || {};
        el.innerHTML = t ? `<img src="${esc(t)}" alt="${esc(g.caption || g.name)}">` : '<span class="ph">미리보기 없음</span>';
      });
      const st = host.querySelector('.gal .pj-iup .st'); if (st && galMsg && !galBusy) { st.className = 'st err'; st.textContent = galMsg; }
      if (view === 'detail' && dtab === 'gallery' && cur === cid) loadGalThumbs(cid);
    });
}

const readUrl = f => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error('파일을 읽지 못했습니다')); r.readAsDataURL(f); });
/** 가로 800px 미리보기 JPEG. 브라우저가 못 여는 형식이면 빈 값 */
function makeThumb(url) {
  return new Promise(ok => {
    const im = new Image();
    im.onload = () => {
      try {
        const k = Math.min(1, GAL_THUMB_W / (im.naturalWidth || GAL_THUMB_W));
        const c = document.createElement('canvas');
        c.width = Math.max(1, Math.round(im.naturalWidth * k)); c.height = Math.max(1, Math.round(im.naturalHeight * k));
        const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
        g.imageSmoothingQuality = 'high'; g.drawImage(im, 0, 0, c.width, c.height);
        ok({ thumb: c.toDataURL('image/jpeg', 0.84), w: im.naturalWidth, h: im.naturalHeight });
      } catch (e) { ok({ thumb: '', w: 0, h: 0 }); }
    };
    im.onerror = () => ok({ thumb: '', w: 0, h: 0 });
    im.src = url;
  });
}

async function galUpload(files) {
  const c = byId(cur); if (!c || galBusy || !shared()) return;
  const list = Array.from(files || []).filter(f => /^image\//.test(f.type) || /\.(heic|heif)$/i.test(f.name));
  if (!list.length) { galMsg = '사진 파일만 올릴 수 있습니다'; render(); return; }
  galMsg = '';
  let done = 0;
  const skipped = [];
  for (const f of list) {
    if (f.size > GAL_MAX_BYTES) { skipped.push(`${f.name}(20MB 넘음)`); continue; }
    galBusy = `올리는 중 ${done + 1}/${list.length} · ${f.name}`; render();
    try {
      const data = await readUrl(f);
      const t = await makeThumb(data);
      // 미리보기를 못 만드는 형식(이 브라우저가 못 여는 HEIC 등)은 고객 화면에서도 안 보이므로 받지 않음
      if (!t.thumb) { skipped.push(`${f.name}(이 브라우저에서 열 수 없는 형식, JPG로 바꿔 올려 주세요)`); continue; }
      const mime = f.type || (/\.heif$/i.test(f.name) ? 'image/heif' : 'image/heic');
      const j = await MR.post({ action: 'gallery', op: 'add', cid: c.id, name: f.name, mime, data, thumb: t.thumb, w: t.w, h: t.h });
      if (j.saved) gThumbs.set(j.saved, t.thumb);
      if (j.gallery) { gallery = j.gallery; saveCache(); }
      done++;
    } catch (e) {
      galMsg = /unknown action/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 사진을 올릴 수 있습니다' : `${f.name}: 올리지 못했습니다. ${e.message}`;
      break;
    }
  }
  if (skipped.length && !galMsg) galMsg = '올리지 않은 사진: ' + skipped.join(', ');
  galBusy = ''; render();
}

async function galOp(op, d, label) {
  if (galBusy || !shared()) return false;
  galBusy = label || '저장하는 중'; galMsg = ''; render();
  let ok = true;
  try {
    const j = await MR.post(Object.assign({ action: 'gallery', op }, d));
    if (j.gallery) { gallery = j.gallery; saveCache(); }
    if (op === 'delete') gThumbs.delete(d.fid);
  } catch (e) { galMsg = '저장하지 못했습니다. ' + e.message; ok = false; }
  galBusy = ''; render();
  return ok;
}

async function galView(fid) {
  const g = gallery.find(x => x.id === fid); if (!g) return;
  // 미리보기를 먼저 크게 띄우고, 원본이 오면 바꿔 끼움
  gViewer = { id: fid, name: g.name, caption: g.caption, url: gThumbs.get(fid) || '', full: false }; render();
  try {
    const j = await MR.get({ action: 'gallery', op: 'full', fid });
    if (gViewer && gViewer.id === fid) { gViewer.url = j.image.url; gViewer.full = true; render(); }
  } catch (e) { galMsg = '원본을 불러오지 못했습니다. ' + e.message; gViewer = null; render(); }
}

/** 상세 화면의 마일리지: 잔액, 적립 예정, 내역, 넣기 */
function pointsHtml(c) {
  if (!c.name) return `<section class="ck-group crm-points"><h2 class="sec-h ko"><span>마일리지<small>고객 이름으로 묶음</small></span><span class="n"></span></h2>
    <p class="ck-none">마일리지는 고객 이름으로 묶어서, 이름을 적으면 쓸 수 있습니다.</p></section>`;
  const list = pointsOf(c.name), bal = list.reduce((m, p) => m + (+p.amount || 0), 0);
  const pend = pendingPoints(c.name);
  const soon = list.filter(p => p.expire && +p.amount > 0 && p.expire >= ymd(new Date()) && p.expire <= ymd(new Date(Date.now() + 30 * 864e5)));
  const rows = list.map(p => `<li class="t-${POINT_TYPES.indexOf(p.type)}"><span class="at">${esc(fmtDay(p.date))}<small>${esc(String(p.date).slice(0, 4))}</small></span><span class="st">${esc(p.type)}</span>
    <span class="tx">${esc(String(p.memo || '').replace(/^\[견적 결제\]\s*/, ''))}${p.expire ? `<small class="ex">${esc(fmtDay(p.expire))}까지</small>` : ''}${/^\[견적 결제\]/.test(p.memo || '') ? '<small class="ex">견적 지불 현황에서 자동</small>' : ''}</span>
    <span class="by"><b class="${+p.amount < 0 ? 'neg' : ''}">${signed(+p.amount)}</b> ${esc(p.by)}${/^\[견적 결제\]/.test(p.memo || '') ? '' : ` <button class="crm-pdel" data-pdel="${esc(p.id)}">${ptArmed === p.id ? '한 번 더 누르면 지워짐' : '지우기'}</button>`}</span></li>`).join('');
  const today = ymd(new Date());
  return `<section class="ck-group crm-points"><h2 class="sec-h ko"><span>마일리지<small>${esc(c.name)} 고객의 모든 건 합계 · 이름으로 묶음</small></span><span class="n">${list.length || ''}</span></h2>
    <div class="crm-pbal"><div><span class="lb">잔액</span><span class="v">${wonFull(bal)}</span></div>
      <div><span class="lb">적립 합계</span><span class="s">${wonFull(list.filter(p => +p.amount > 0).reduce((m, p) => m + +p.amount, 0))}</span></div>
      <div><span class="lb">사용 · 소멸 합계</span><span class="s">${wonFull(-list.filter(p => +p.amount < 0).reduce((m, p) => m + +p.amount, 0))}</span></div>
      ${soon.length ? `<div class="warn"><span class="lb">30일 안에 기한</span><span class="s">${soon.length}건</span></div>` : ''}</div>
    ${pend.map(x => `<p class="crm-ppend">견적 ${esc(x.q.no)}${x.q.title ? ' ' + esc(x.q.title) : ''} 결제 완료, ${esc(Math.round(POINT_RATE * 100))}% 적립 예정 <b>${wonFull(x.amount)}</b>
      <button class="pj-btn pri" data-accrue="${esc(x.q.id)}"${busy ? ' disabled' : ''}>적립하기</button></p>`).join('')}
    ${rows ? `<ol class="crm-log crm-plog">${rows}</ol>` : '<p class="ck-none">아직 마일리지 내역이 없습니다.</p>'}
    <form class="crm-pt-form" autocomplete="off">
      <select name="type" aria-label="구분">${POINT_TYPES.map(t => `<option>${t}</option>`).join('')}</select>
      <input name="amount" inputmode="numeric" placeholder="금액" aria-label="금액" required>
      <input name="date" type="date" value="${today}" aria-label="날짜">
      <input name="memo" placeholder="내용 (구매 적립, 부품 구매에 사용, 행사 적립)" aria-label="내용" maxlength="200">
      <label class="ex"><span>유효기한</span><input name="expire" type="date" aria-label="유효기한 (적립일 때, 비워두면 없음)"></label>
      <button type="submit" class="pj-btn"${busy ? ' disabled' : ''}>넣기</button>
    </form>
    <p class="crm-phint">조정은 적은 부호 그대로(늘리면 +, 줄이면 −) 들어갑니다. 견적 지불 현황에서 결제 수단을 '마일리지'로 적으면 사용으로 자동 기록됩니다.</p>
  </section>`;
}

/** 마일리지 화면: 고객별 잔액과 적립 예정 */
function pointsPage() {
  const people = pointPeople();
  const q = (ui.pq || '').trim().toLowerCase();
  const list = people.filter(p => !q || p.name.toLowerCase().includes(q)).sort((a, b) => (b.pending ? 1 : 0) - (a.pending ? 1 : 0) || b.bal - a.bal);
  const month = ymd(new Date()).slice(0, 7);
  const mEarn = points.filter(p => String(p.date).slice(0, 7) === month && +p.amount > 0).reduce((m, p) => m + +p.amount, 0);
  const mUse = -points.filter(p => String(p.date).slice(0, 7) === month && +p.amount < 0).reduce((m, p) => m + +p.amount, 0);
  const total = people.reduce((m, p) => m + p.bal, 0);
  const pend = pendingPoints('');
  // 이름으로 고객 건 하나를 찾아 상세로 (가장 최근 건)
  const caseOf = name => customers.filter(c => normName(c.name) === normName(name)).sort((a, b) => String(b.updatedAt || b.createdAt).localeCompare(String(a.updatedAt || a.createdAt)))[0];
  const rows = list.map(p => {
    const c = caseOf(p.name);
    return `<li><button class="crm-prow"${c ? ` data-open="${esc(c.id)}"` : ' disabled'}>
      <span class="nm">${esc(p.name)}${p.pending ? `<small class="pd">적립 예정 ${wonFull(p.pending)}</small>` : ''}</span>
      <span class="n">${wonFull(p.earn)}</span><span class="n">${wonFull(p.use)}</span><span class="n b">${wonFull(p.bal)}</span><span class="n d">${esc(fmtDay(p.last))}</span></button></li>`;
  }).join('');
  return `<div class="pj-head"><button class="pj-back" data-go="list"><span aria-hidden="true">←</span> 고객 목록</button></div>
  <div class="crm-week"><div><h2>마일리지</h2><p>${people.filter(p => p.bal).length}명<i class="dot">·</i>총 잔액 ${wonFull(total)}<i class="dot">·</i>이번 달 적립 ${wonFull(mEarn)}<i class="dot">·</i>사용 ${wonFull(mUse)}${pend.length ? `<i class="dot">·</i>적립 예정 ${pend.length}건 ${wonFull(pend.reduce((m, x) => m + x.amount, 0))}` : ''}</p></div></div>
  ${pend.length ? `<section class="ck-group"><h2 class="sec-h ko"><span>적립 예정<small>계약 상태로 결제를 다 받은 견적, 최종 견적 금액의 ${esc(Math.round(POINT_RATE * 100))}%</small></span><span class="n">${pend.length}</span></h2>
    ${pend.map(x => `<p class="crm-ppend"><button class="crm-qlink" data-open="${esc(x.c.id)}">${esc(x.c.name)}</button> 견적 ${esc(x.q.no)}${x.q.title ? ' ' + esc(x.q.title) : ''}, ${wonFull(x.q.total)} → <b>${wonFull(x.amount)}</b>
      <button class="pj-btn pri" data-accrue="${esc(x.q.id)}"${busy ? ' disabled' : ''}>적립하기</button></p>`).join('')}</section>` : ''}
  <div class="ck-tabs crm-tabs"><span class="ck-tab" aria-selected="true"><span class="nm">고객별 잔액</span><span class="ct">${list.length}</span></span>
    <label class="crm-q"><input class="crm-pq" value="${esc(ui.pq || '')}" placeholder="고객 이름 찾기" aria-label="마일리지 고객 찾기" autocomplete="off"></label></div>
  ${list.length ? `<div class="crm-phead" aria-hidden="true"><span>고객</span><span class="n">적립</span><span class="n">사용 · 소멸</span><span class="n">잔액</span><span class="n">최근</span></div><ol class="crm-prows">${rows}</ol>`
    : `<p class="ck-none">${points.length ? '맞는 고객이 없습니다.' : '아직 마일리지 내역이 없습니다. 고객 상세 화면의 마일리지 칸에서 넣거나, 결제를 다 받은 견적을 적립하면 여기에 모입니다.'}</p>`}`;
}

/** 이 고객 건의 견적 (견적 앱에서 고객 건을 고르고 저장한 것). 누르면 견적 패널로 */
function quotesHtml(c) {
  if (!window.MYRUBI_QUOTE) return '';
  const mine = quotes.filter(q => q.cid === c.id).sort((a, b) => String(b.at).localeCompare(String(a.at)));
  const wonFull = v => (+v || 0).toLocaleString('ko-KR') + '원';
  return `<section class="ck-group crm-quotes"><h2 class="sec-h ko"><span>견적<small>견적 앱에서 이 고객 건으로 저장한 견적</small></span><span class="n">${mine.length || ''}</span></h2>
    ${mine.length ? `<ol class="crm-log">${mine.map(q => `<li><span class="at">${esc(fmtDay(q.at))}<small>${esc(String(q.at).slice(11, 16))}</small></span><span class="st">${esc(q.status)}</span>
      <span class="tx"><button class="crm-qlink" data-quote="${esc(q.id)}">${esc(q.no)}${q.title ? ' ' + esc(q.title) : ''}</button></span><span class="by">${esc(wonFull(q.total))}${+q.paid ? ` · 지불 ${esc(wonFull(q.paid))}` : ''}</span></li>`).join('')}</ol>` : ''}
    <button class="crm-more" data-quote-new="${esc(c.id)}">+ 이 고객 건으로 견적 만들기</button></section>`;
}

// ─────────── 취소 처리 (2026-12-22) ───────────
// 접수 → 해당하는 단계만 체크 → 완료, 또는 철회. 단계와 금액은 서버(Code.gs cancelSteps_)가 계산해 주고 여기서는 그리기만 함
// 사유·환불 방식은 Code.gs 의 CANCEL_REASONS·CANCEL_METHODS 와 같게
const CX_REASONS = ['단순 변심', '납기 지연', '가격 · 예산', '사양 · 사이즈', '다른 제품 구매', '재고 없음 · 단종', '개인 사정', '기타'];
const CX_METHODS = ['미정', '계좌 이체', '카드 취소', '현금', '환불 없음'];
const cxReady = () => shared() && Array.isArray(cancels);   // 서버가 새 판일 때만
const cxOf = cid => (cancels || []).find(x => x.cid === cid && x.state !== '철회');
const cxOpen = () => (cancels || []).filter(x => x.state === '진행중' && byId(x.cid));
const cxDue = f => Math.max(0, +digits(f.elements.namedItem('recv').value) - +digits(f.elements.namedItem('fee').value));

/** 목록 줄에 붙는 한 줄 요약 */
function cxLine(c) {
  const x = c.stage === END && cxOf(c.id); if (!x) return '';
  const done = x.steps.filter(s => s.done).length;
  const t = x.state === '완료' ? ['처리 완료', x.reason] : [`처리 중 ${done}/${x.steps.length}`, x.reason, x.left ? '남은 환불 ' + wonFull(x.left) : ''];
  return `<span class="cx-line${x.state === '완료' ? '' : ' on'}">${esc(t.filter(Boolean).join(' · '))}</span>`;
}

function cxForm(c, x) {
  const paid = quotes.filter(q => q.cid === c.id).reduce((m, q) => m + (+q.recv || 0), 0) || +c.amount || 0;
  const v = x || { reason: CX_REASONS[0], detail: '', reqAt: ymd(new Date()), method: '미정', owner: c.owner || me(), recv: paid, fee: 0 };
  const opt = (list, sel) => list.map(o => `<option value="${esc(o)}"${o === sel ? ' selected' : ''}>${esc(o)}</option>`).join('');
  const ms = members(); if (v.owner && !ms.includes(v.owner)) ms.push(v.owner);
  const n = a => (+a || 0).toLocaleString('ko-KR');
  return `<form class="pj-form cx-form" autocomplete="off">
    <label><span>취소 사유</span><select name="reason">${opt(CX_REASONS, v.reason)}</select></label>
    <label><span>요청일</span><input name="reqAt" type="date" value="${esc(v.reqAt)}" required></label>
    <label><span>환불 방식</span><select name="method">${opt(CX_METHODS, v.method)}</select></label>
    <label><span>담당</span><select name="owner"><option value="">없음</option>${opt(ms, v.owner)}</select></label>
    <label><span>받은 금액 (원, 마일리지 제외)</span><input name="recv" value="${n(v.recv)}" inputmode="numeric"></label>
    <label><span>공제액 (원)</span><input name="fee" value="${n(v.fee)}" inputmode="numeric"></label>
    <p class="cx-due">환불 예정액 <b data-cxdue>${wonFull(Math.max(0, v.recv - v.fee))}</b></p>
    <label class="wide"><span>내용</span><textarea name="detail" rows="2" maxlength="1000" placeholder="고객이 말한 이유, 공제 근거, 환불 약속일">${esc(v.detail)}</textarea></label>
    <div class="pj-fbtn"><button type="submit" class="pri"${busy ? ' disabled' : ''}>${x ? '저장' : '취소 접수'}</button><button type="button" data-cx="formclose">닫기</button>
      ${x || c.stage === END ? '' : '<button type="button" data-cx="plain">접수 없이 단계만 취소로</button>'}</div></form>`;
}

function cxHtml(c) {
  if (!cxReady()) return '';
  const x = cxOf(c.id), old = cancels.filter(o => o.cid === c.id && o.state === '철회');
  const oldHtml = old.length ? `<p class="crm-phint">${old.map(o => `${fmtDay(o.reqAt)} ${esc(o.reason)} 취소 접수 → ${fmtDay(o.closedAt)} 철회${o.closedBy ? ' (' + esc(o.closedBy) + ')' : ''}`).join('<br>')}</p>` : '';
  const sec = (sub, n, body) => `<section class="ck-group cx t-end"><h2 class="sec-h ko"><span>취소 처리<small>${sub}</small></span><span class="n">${n}</span></h2>${body}${oldHtml}</section>`;
  if (!x) {
    if (cxEdit) return sec('접수하면 단계가 취소로 바뀌고 처리할 일이 정리됩니다', '', cxForm(c, null));
    if (c.stage === END) return sec('취소 접수 기록이 없습니다', '', '<button class="crm-more" data-cx="form">취소 접수 기록 남기기</button>');
    return oldHtml ? sec('', '', '') : '';
  }
  const live = x.state === '진행중', dis = busy ? ' disabled' : '';
  const done = x.steps.filter(s => s.done).length;
  const ACT = {
    mile: s => [s.n > 0 ? `적립 ${wonFull(s.n)} 회수` : `사용한 ${wonFull(-s.n)} 돌려주기`, s.n > 0 ? '이 건으로 쌓인 마일리지를 잔액에서 뺍니다' : '이 건에 쓴 마일리지를 잔액에 다시 넣습니다'],
    quote: s => [`견적 ${s.n}건 취소로`, '연결된 견적의 상태를 취소로 바꿉니다'],
    portal: s => [`공개 ${s.n}건 끝내기`, '고객 포털에서 이 건의 견적이 보이지 않게 합니다'],
  };
  const HINT = {
    refund: s => `${x.method} · 환불 예정 ${wonFull(x.due)}${s.n ? ` · 견적에 적은 환불 ${wonFull(s.n)}` : ''}. 견적 지불 현황에 '환불' 줄로 적으면 자동으로 체크됩니다`,
    receipt: () => '현금영수증 · 세금계산서 · 카드 전표 취소', order: () => '공급처 발주 취소, 이미 들어온 물건은 재고로', notify: () => '취소 확인과 환불 일정 안내',
  };
  const rows = x.steps.map(s => {
    const who = s.at ? `${esc(s.by)} ${esc(fmtDay(s.at))}` : s.done ? '확인됨' : '';
    const act = !s.done && ACT[s.k] ? ACT[s.k](s) : null;
    const hint = act ? act[1] : HINT[s.k] ? HINT[s.k](s) : '';
    const nm = `<span class="nm">${esc(s.name)}${hint ? `<small>${esc(hint)}</small>` : ''}</span>`;
    return `<li class="${s.done ? 'done' : ''}">${s.manual ? `<label><input type="checkbox" data-cxstep="${s.k}"${s.done ? ' checked' : ''}${live && !busy ? '' : ' disabled'}>${nm}</label>`
      : `<div><input type="checkbox"${s.done ? ' checked' : ''} disabled aria-label="${esc(s.name)}">${nm}</div>`}
      ${act && live ? `<button class="pj-btn" data-cx="${s.k}"${dis}>${esc(act[0])}</button>` : `<span class="by">${who}</span>`}</li>`;
  }).join('');
  const money = [['받은 금액', x.recv], ['공제액', x.fee], ['환불 예정액', x.due], ['남은 환불', x.left]];
  return sec(`${esc(x.reason)}<i class="dot">·</i>${fmtDay(x.reqAt)} 요청<i class="dot">·</i>${esc(x.prev)} 단계에서 접수${x.owner ? `<i class="dot">·</i>담당 ${esc(x.owner)}` : ''}`,
    x.state === '완료' ? '완료' : `${done}/${x.steps.length}`,
    cxEdit && live ? cxForm(c, x) : `<div class="crm-pbal">${money.map(([l, v]) => `<div><span class="lb">${l}</span><span class="s">${wonFull(v)}</span></div>`).join('')}</div>
    ${x.detail ? `<p class="cx-detail">${esc(x.detail)}</p>` : ''}
    <ul class="cx-steps">${rows}</ul>
    <div class="cx-btn">${live ? `<button class="pj-btn pri" data-cx="close"${done < x.steps.length || busy ? ' disabled' : ''}>처리 완료</button><button class="pj-btn" data-cx="form"${dis}>접수 내용 고치기</button>`
      : `<span class="by">${esc(x.closedBy)} ${esc(fmtDay(x.closedAt))} 완료</span><button class="pj-btn" data-cx="reopen"${dis}>다시 열기</button>`}
      <button class="pj-btn" data-cx="revert"${dis}>취소 철회</button></div>`);
}

/** 취소 처리 현황 (#customers/cancel) */
function cxPage() {
  const back = '<div class="pj-head"><button class="pj-back" data-go="list"><span aria-hidden="true">←</span> 고객 목록</button></div>';
  if (!cxReady()) return `${back}<p class="ck-none">${!loaded ? '불러오는 중입니다.' : shared() ? 'Apps Script를 새 버전으로 배포해야 취소 처리를 쓸 수 있습니다.' : '회사 구글 계정으로 로그인해야 쓸 수 있습니다.'}</p>`;
  const all = cancels.filter(x => x.state !== '철회' && byId(x.cid)), open = cxOpen(), year = String(new Date().getFullYear());
  const thisYear = all.filter(x => String(x.reqAt).slice(0, 4) === year);
  const left = open.reduce((m, x) => m + (+x.left || 0), 0);
  const by = CX_REASONS.map(r => [r, thisYear.filter(x => x.reason === r).length]).filter(r => r[1]).sort((a, b) => b[1] - a[1]);
  const max = by.length ? by[0][1] : 1;
  const part = (name, sub, list, none) => `<section class="ck-group t-end"><h2 class="sec-h ko"><span>${name}${sub ? `<small>${sub}</small>` : ''}</span><span class="n">${list.length}</span></h2>
    ${list.length ? `<ol class="crm-rows">${list.map(rowHtml).join('')}</ol>` : `<p class="ck-none">${none}</p>`}</section>`;
  const of = st => all.filter(x => x.state === st).sort((a, b) => String(b.reqAt).localeCompare(String(a.reqAt))).map(x => byId(x.cid));
  const bare = customers.filter(c => c.stage === END && !cxOf(c.id)).sort(byStage);
  return `${back}<div class="crm-week"><div><h2>취소 처리</h2><p>처리 중 ${open.length}건<i class="dot">·</i>남은 환불 ${wonFull(left)}<i class="dot">·</i>${year}년 접수 ${thisYear.length}건</p></div></div>
    ${by.length ? `<ul class="cx-bars" aria-label="${year}년 취소 사유">${by.map(([r, n]) => `<li><span>${esc(r)}</span><i style="width:${Math.round(n / max * 100)}%"></i><b>${n}</b></li>`).join('')}</ul>` : ''}
    ${part('처리 중', '', of('진행중'), '처리 중인 취소가 없습니다.')}
    ${bare.length ? part('접수 기록 없음', '단계만 취소로 둔 건. 보류도 여기에 있습니다', bare, '') : ''}
    ${part('처리 완료', '', of('완료'), '아직 완료한 취소가 없습니다.')}`;
}

/** 고객 건 칸을 고치던 중이면 먼저 저장 (취소 처리로 다시 그려질 때 사라지지 않게) */
async function flushForm(c) {
  const f = host.querySelector('.crm-form'); if (!f || !c) return true;
  const a = pickFields(formData(f)), b = pickFields(c);
  a.stage = b.stage;
  return FIELDS.every(k => a[k] === b[k]) || !!(await run('update', Object.assign({ id: c.id }, a)));
}

async function runCancel(op, d) {
  busy = true; msg = ''; render();
  let ok = true;
  try {
    const j = await MR.post(Object.assign({ action: 'cancel', op }, d));
    customers = j.customers || []; logs = j.crmLogs || []; quotes = j.quotes || quotes; points = j.points || points; cancels = j.cancels || []; gallery = j.gallery || gallery; loaded = true;
    saveCache();
  } catch (e) {
    msg = /unknown action/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 취소를 처리할 수 있습니다' : '취소를 저장하지 못했습니다. ' + e.message;
    ok = false;
  }
  busy = false;
  return ok;
}

async function onCancel(k) {
  const c = byId(cur); if (!c || busy) return;
  if (k === 'formclose') { cxEdit = false; dirty = false; render(); return; }
  if (!(await flushForm(c))) { render(); return; }
  dirty = false;
  const x = cxOf(c.id);
  if (k === 'form') {
    cxEdit = true; render();
    const s = host.querySelector('.cx'); if (s) s.scrollIntoView({ block: 'start', behavior: 'smooth' });
    return;
  }
  if (k === 'plain') { cxEdit = false; await run('update', Object.assign({}, byId(cur), { stage: END })); render(); return; }
  if (!x) return;
  if (k === 'revert' && !confirm(`취소를 철회하고 '${x.prev}' 단계로 되돌릴까요? 이 취소로 바꾼 견적 상태와 마일리지 정리도 되돌립니다. 끝낸 고객 포털 공개는 견적에서 다시 공개해야 합니다.`)) return;
  if (k === 'portal' && !confirm('고객 포털 공개를 끝낼까요? 고객이 이 건의 견적을 더 이상 볼 수 없습니다.')) return;
  await runCancel(k, { id: x.id });
  render();
}

// ─── 주간 보고 붙여넣기 ───
function importHtml() {
  const head = `<div class="pj-head"><button class="pj-back" data-go="list"><span aria-hidden="true">←</span> 고객 목록</button>
    <div class="pj-ttl"><h2>주간 보고 붙여넣기</h2></div>
    <p class="pj-meta">구분 제목(개별 아카이브, 루비 브랜드, 컴포넌트 및 기타 브랜드) 아래에 "이름 : 내용" 줄로 적은 보고를 그대로 붙여넣으세요. 이미 있는 고객은 이름으로 찾아 이어서 기록합니다.</p></div>`;
  if (!draft) {
    return `${head}<form class="crm-paste" autocomplete="off">
      <textarea name="text" rows="16" placeholder="${esc(weekOf(new Date()).label)} 고객 CRM 현황&#10;&#10;개별 아카이브&#10;* 이름 (소속) : 현재 상황&#10;&#10;루비 브랜드&#10;* 이름 : 현재 상황">${esc(pasted)}</textarea>
      <div class="pj-fbtn"><button type="submit" class="pri">읽기</button><button type="button" data-go="list">취소</button></div></form>`;
  }
  const rows = draft.map((d, i) => {
    const cands = draftCands(d);
    return `<li class="crm-dr${d.skip ? ' skip' : ''}" data-i="${i}">
      <label class="ck-chk"><input type="checkbox" data-dkeep="${i}"${d.skip ? '' : ' checked'} aria-label="${esc(nameOf(d))} 넣기"><span class="box" aria-hidden="true"></span></label>
      <div class="crm-dm">
        <p class="nm">${nameHtml(d)}${d.phone || d.tail || d.info ? `<small>${esc([d.phone || (d.tail ? '뒷자리 ' + d.tail : ''), d.info].filter(Boolean).join(' · '))}</small>` : ''}<span class="gp">${esc(GROUP_SHORT[d.group])}</span></p>
        <p class="me">${esc(d.memo)}</p>
        <div class="crm-df">
          <select data-dfield="target" aria-label="연결할 고객"><option value="">새 고객</option>${cands.map(c => `<option value="${esc(c.id)}"${d.target === c.id ? ' selected' : ''}>기존 · ${esc(c.item || nameOf(c))}${d.name ? '' : ' · ' + esc(nameOf(c))} (${esc(stName(c.stage))})</option>`).join('')}</select>
          <select data-dfield="stage" aria-label="단계">${ALL_STAGES.map(st => `<option value="${esc(st)}"${st === d.stage ? ' selected' : ''}>${esc(stName(st))}</option>`).join('')}</select>
          <input data-dfield="item" value="${esc(d.item)}" placeholder="브랜드·모델" aria-label="브랜드·모델">
          <input data-dfield="flag" value="${esc(d.flag)}" placeholder="확인 필요" aria-label="확인 필요">
        </div>
      </div></li>`;
  }).join('');
  const n = draft.filter(d => !d.skip).length;
  return `${head}<p class="crm-dsum">${draft.length}줄을 읽었습니다. 단계는 내용의 단어로 추정한 값이니 확인하고 고쳐 주세요.</p>
    <ol class="crm-drows">${rows}</ol>
    <div class="pj-fbtn crm-dbtn"><button type="button" class="pri" data-dsave${busy || !n ? ' disabled' : ''}>${n}건 저장</button><button type="button" data-dback>다시 붙여넣기</button></div>`;
}

const GROUP_RE = [[/아카이브|아카아브|아카이부/, GROUPS[0]], [/루비\s*브랜드/, GROUPS[1]], [/컴포넌트|기타\s*브랜드/, GROUPS[2]]];
const STAGE_RE = [
  [/루비\s*케어/, '루비케어'], [/출고\s*(완료|했|함|됨|하였)/, '출고'], [/조립\s*(진행|중)/, '조립'],
  [/입고\s*(완료|됨|되었)/, '입고'], [/발주|수급|조립\s*예정/, '발주'], [/예약/, '예약금'],
  [/계약금|계약\s*완료|계약(?!\s*예정)/, '계약금'], [/견적/, '견적'], [/상담|원함|요청|희망|문의/, '상담'],
];
function guessStage(t) { for (const [re, st] of STAGE_RE) if (re.test(t)) return st; return '문의'; }
function guessFlag(t) {
  const f = [];
  if (/지연/.test(t)) f.push('지연');
  if (/미정|선택하지\s*않|확답|결정\s*예정/.test(t)) f.push('사양 미정');
  return f.join(', ');
}
const PERSON_RE = /지인|유저|고객|소개|매니저|대표|부회장|회장|님$/;
/** 내용에서 브랜드·모델로 보이는 첫 구절. 사람 소개("○○ 지인", "미니벨로 유저")나 너무 짧은 구절은 건너뜀 */
function guessItem(t) {
  const parts = String(t).split(/[,，.。]\s*/).map(x => x.trim()).filter(Boolean);
  for (const p of parts) {
    if (PERSON_RE.test(p) || /에서\s/.test(p) || p.length < 4) continue;
    const s = p.replace(/(을|를)\s*기반으로.*$/, '').replace(/\s*(계약금|견적|상담|예약|계약|조립|입고|발주|구매|진행)\S*.*$/, '').replace(/(을|를)$/, '').trim();
    if (s.length > 1 && s.length <= 60) return s;
  }
  return '';
}
/** 내용 첫 구절이 사람 소개면 고객 정보로 */
function guessInfo(t) { const p = String(t).split(/[,，]/)[0].trim(); return PERSON_RE.test(p) && p.length <= 30 ? p : ''; }
function guessAmount(t) {
  const m = String(t).match(/계약금\s*([\d,.]+)\s*(만\s*원|만원|만|원)?/);
  if (!m) return '';
  const n = parseFloat(m[1].replace(/,/g, '')); if (!n) return '';
  return String(Math.round(/만/.test(m[2] || '') ? n * 10000 : n));
}

/** 붙여넣은 줄과 같은 고객으로 보이는 기존 건 (최근 건 먼저). 이름 → 전화번호 → '이름 미확인 ·1234'의 뒷자리 */
function draftCands(d) {
  const list = d.name ? customers.filter(c => normName(c.name) === normName(d.name))
    : digits(d.phone) ? customers.filter(c => digits(c.phone) === digits(d.phone))
    : d.tail ? customers.filter(c => !c.name && tail4(c.phone) === d.tail) : [];
  return list.sort((a, b) => String(b.updatedAt || b.createdAt).localeCompare(String(a.updatedAt || a.createdAt)));
}
/** 주간 보고에 쓰는 이름. 이름 미확인은 전화번호 뒷자리만 (보고를 메신저로 돌려도 번호 전체가 나가지 않게) */
const reportName = c => c.name || (tail4(c.phone) ? `${NO_NAME} ·${tail4(c.phone)}` : NO_NAME);

/** 붙여넣은 보고 → [{ name, phone, tail, info, group, memo, stage, item, flag, amount, target, skip }]
 *  이름 자리에 전화번호를 적거나 '이름 미확인 ·1234'(주간 보고 만들기의 꼴)로 적은 줄은 이름 없이 넣음 */
function parseReport(text) {
  const out = [];
  let group = GROUPS[GROUPS.length - 1], last = null;
  String(text || '').split(/\r?\n/).forEach(raw => {
    const line = raw.replace(/^[\s*\-•·◦▪︎●○]+/, '').trim();
    if (!line) return;
    const m = line.match(/^([^:：]{1,24}?)\s*[:：]\s*(.+)$/);
    if (!m) {
      const g = GROUP_RE.find(([re]) => re.test(line));
      if (g && line.length <= 30) { group = g[1]; last = null; return; }
      if (/CRM|현황|주차/.test(line) && !last) return;   // 제목 줄
      if (last) last.memo += ' ' + line;                 // 앞 고객 내용이 이어진 줄
      return;
    }
    const head = m[1].trim();
    const pm = head.match(/^(.+?)\s*[(（](.+?)[)）]\s*$/);
    let name = (pm ? pm[1] : head).replace(/\s+/g, ' ').trim(), phone = '', tail = '';
    if (PHONE_RE.test(name) && digits(name).length >= 8) { phone = fmtPhone(name); name = ''; }
    else if (NO_NAME_RE.test(name)) { tail = (name.match(/(\d{4})\s*$/) || [])[1] || ''; name = ''; }
    last = { name, phone, tail, info: pm ? pm[2].trim() : '', group, memo: m[2].trim() };
    out.push(last);
  });
  return out.map(d => {
    // 내용 첫 구절이 사람 소개면 고객 정보로 옮김 ("○○ 매니저 지인, 설리 …")
    const gi = guessInfo(d.memo);
    if (gi && !d.info) { d.info = gi; d.memo = d.memo.slice(d.memo.indexOf(gi) + gi.length).replace(/^[\s,，]+/, ''); }
    const ex = draftCands(d)[0];
    let stage = guessStage(d.memo);
    // 기존 고객이면 단계가 뒤로 가지 않게 (종료는 그대로 존중)
    if (ex && ex.stage !== END && stageIdx(ex.stage) > stageIdx(stage)) stage = ex.stage;
    return Object.assign(d, {
      stage, flag: guessFlag(d.memo), amount: guessAmount(d.memo) || (ex ? ex.amount : ''),
      item: ex && ex.item ? ex.item : guessItem(d.memo), target: ex ? ex.id : '',
      info: d.info || (ex ? ex.info : ''), skip: false,
    });
  });
}

// ─── 주간 보고 만들기 ───
/** 지금 데이터를 매주 쓰던 형식으로. 진행 중인 건 + 이번 주에 구매완료로 넘어간 건 */
function reportText() {
  const wk = weekOf(new Date());
  const pick = c => c.stage !== END && (tierOf(c.stage) !== 'done' || String(c.stageAt) >= wk.start);
  const lines = [`${wk.label} 고객 CRM 현황`, ''];
  GROUPS.forEach(g => {
    const list = customers.filter(c => c.group === g && pick(c)).sort(byStage);
    if (!list.length) return;
    lines.push(g, '');
    list.forEach(c => lines.push(`* ${reportName(c)}${c.info ? ` (${c.info})` : ''} : ${c.memo || c.item || c.stage}`));
    lines.push('');
  });
  const s = stats();
  lines.push(`고객문의 ${s.tier.inq} · 구매진행중 ${s.tier.buy} · 구매완료 ${s.tier.done} · 확인 필요 ${s.flagged}`);
  return lines.join('\n');
}
function reportHtml() {
  return `<div class="pj-head"><button class="pj-back" data-go="list"><span aria-hidden="true">←</span> 고객 목록</button>
    <div class="pj-ttl"><h2>주간 보고</h2><button class="pj-btn pri" data-copy>복사</button></div>
    <p class="pj-meta">진행 중인 고객과 이번 주에 출고된 고객을 구분별로 모았습니다. 복사해서 그대로 쓰면 됩니다.</p></div>
    <textarea class="crm-report" readonly rows="24">${esc(reportText())}</textarea>`;
}

// ─────────── 오른쪽 요약 (첫 화면) ───────────
function renderSummary() {
  if (!summaryEl) return;
  if (!started || (!customers.length && !loaded)) { summaryEl.classList.add('hidden'); return; }
  summaryEl.classList.remove('hidden');
  const s = stats();
  const row = (k, name, n, plus, cls) => `<button class="cs-row${cls ? ' ' + cls : ''}" data-copen="${k}"><span class="nm">${name}</span><span class="ct">${plus ? `<i>+${plus}</i>` : ''}${n}</span></button>`;
  summaryEl.innerHTML = `<p class="kicker"><button data-copen="">Customer</button><span>${esc(s.wk.label.replace(/^\d{4}년 /, ''))}</span></p>
    ${[TIERS[0], { key: 'end', name: '취소' }, ...TIERS.slice(1)].map(t => row(t.key, t.name, s.tier[t.key], s.entered[t.key])).join('')}
    ${s.flagged ? row('flag', '확인 필요', s.flagged, 0, 'warn') : ''}`;
}

// ─────────── 저장 ───────────
const saveCache = () => ls.set(K_CACHE(), JSON.stringify({ customers, logs, quotes, points, gallery, cancels }));
function readLocal() {
  const d = readJson(K_LOCAL, {}); customers = d.customers || []; logs = d.logs || []; points = d.points || [];
  // 로그인 전에는 견적 앱이 이 브라우저에 둔 견적에서 요약을 만듦
  quotes = readJson('myrubi.quote', []).filter(q => q.cid).map(q => ({ id: q.id, no: q.no, cid: q.cid, title: [q.brand, q.model, q.title].filter(Boolean).join(' · '), total: q.total, paid: q.paid, status: q.status, at: q.updatedAt || q.createdAt }));
}
const writeLocal = () => ls.set(K_LOCAL, JSON.stringify({ customers, logs, points }));

async function load() {
  if (!shared()) { readLocal(); loaded = true; if (!dirty) render(); else renderSummary(); return; }
  try {
    const j = await MR.get({ action: 'crm' });
    customers = j.customers || []; logs = j.crmLogs || []; quotes = j.quotes || []; points = j.points || []; cancels = j.cancels || null; gallery = j.gallery || gallery; loaded = true;
    saveCache(); msg = '';
  } catch (e) {
    msg = /unknown action/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 고객관리를 쓸 수 있습니다' : '고객 목록을 불러오지 못했습니다. ' + e.message;
  }
  if (!dirty) render(); else renderSummary();
}

const FIELDS = ['name', 'phone', 'info', 'group', 'item', 'stage', 'memo', 'flag', 'owner', 'amount'];
const pickFields = d => { const o = {}; FIELDS.forEach(k => o[k] = d[k] == null ? '' : String(d[k])); o.amount = o.amount.replace(/[^\d]/g, ''); o.name = o.name.replace(/\s+/g, ' ').trim(); o.phone = fmtPhone(o.phone); return o; };

/** 로그인 전(브라우저 저장)에도 서버와 같은 규칙으로 */
function localUpsert(d) {
  const who = me() || '나', v = pickFields(d);
  const log = o => logs.push({ id: 'l' + Math.random().toString(36).slice(2, 9), cid: o.id, name: o.name, stage: o.stage, memo: o.memo, flag: o.flag, by: who, at: stamp() });
  const c = d.id && byId(d.id);
  if (!c) {
    const o = Object.assign({ id: 'lc' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5) }, v, { stageAt: stamp(), author: who, createdAt: stamp(), updatedAt: '' });
    customers.push(o); log(o); return o.id;
  }
  const changed = c.stage !== v.stage || c.memo !== v.memo || c.flag !== v.flag;
  if (c.stage !== v.stage) c.stageAt = stamp();
  Object.assign(c, v, { updatedAt: stamp() });
  if (changed) log(c);
  return c.id;
}

/** op: add / update / delete / bulk. add 는 새 id 를 돌려줌, 실패하면 false */
async function run(op, d) {
  busy = true; msg = ''; render();
  let out = true;
  try {
    if (shared()) {
      const body = op === 'bulk' ? { rows: d.rows.map(r => Object.assign({ id: r.id || '' }, pickFields(r))) } : op === 'delete' ? { id: d.id } : Object.assign({ id: d.id || '' }, pickFields(d));
      const j = await MR.post(Object.assign({ action: 'crm', op }, body));
      customers = j.customers || []; logs = j.crmLogs || []; quotes = j.quotes || quotes; points = j.points || points; cancels = j.cancels || null; gallery = j.gallery || gallery; loaded = true;
      saveCache();
      out = j.saved || true;
    } else {
      if (op === 'delete') { customers = customers.filter(c => c.id !== d.id); logs = logs.filter(l => l.cid !== d.id); }
      else if (op === 'bulk') d.rows.forEach(localUpsert);
      else out = localUpsert(op === 'add' ? Object.assign({}, d, { id: '' }) : d);
      writeLocal();
    }
  } catch (e) {
    msg = /unknown action/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 고객관리를 저장할 수 있습니다' : '저장하지 못했습니다. ' + e.message;
    out = false;
  }
  busy = false;
  return out;
}

/** 마일리지 op: add / delete */
async function runPoint(op, d) {
  busy = true; msg = ''; render();
  let ok = true;
  try {
    if (shared()) {
      const j = await MR.post(Object.assign({ action: 'point', op }, d));
      customers = j.customers || customers; logs = j.crmLogs || logs; quotes = j.quotes || quotes; points = j.points || []; cancels = j.cancels || null; gallery = j.gallery || gallery; loaded = true;
      saveCache();
    } else if (op === 'delete') { points = points.filter(p => p.id !== d.id); writeLocal(); }
    else {
      if (d.qid && d.type === '적립' && points.some(p => p.qid === d.qid && p.type === '적립')) throw new Error('이미 적립한 견적입니다');
      let a = Math.round(+String(d.amount).replace(/[^\d.\-]/g, '') || 0);
      if (!a) throw new Error('금액을 적어 주세요');
      if (d.type === '적립') a = Math.abs(a); if (d.type === '사용' || d.type === '소멸') a = -Math.abs(a);
      points.push({ id: 'lp' + Date.now().toString(36), name: d.name, cid: d.cid || '', qid: d.qid || '', type: d.type, amount: String(a), memo: d.memo || '', date: d.date || ymd(new Date()), expire: d.expire || '', by: me() || '나', createdAt: stamp() });
      writeLocal();
    }
  } catch (e) {
    msg = /unknown action/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 마일리지를 저장할 수 있습니다' : '마일리지를 저장하지 못했습니다. ' + e.message;
    ok = false;
  }
  busy = false; ptArmed = '';
  return ok;
}

// ─────────── 조작 ───────────
function go(v, id, tab) {
  if (v !== 'detail' || id !== cur) { gViewer = null; galMsg = ''; }
  dtab = v === 'detail' ? (tab || (id === cur ? dtab : 'info')) : 'info';
  if (v !== 'detail' || id !== cur) cxEdit = false;
  view = v; cur = id || null; dirty = false; msg = '';
  if (v !== 'new') preset = null;
  if (v !== 'import') { draft = null; }
  render();
  const b = host && host.querySelector('.ck-body'); if (b) b.scrollTop = 0;
  if (v === 'new') { const f = host.querySelector('.crm-form input[name=name]'); if (f && !preset) f.focus(); else if (f) { const it = host.querySelector('.crm-form input[name=item]'); if (it) it.focus(); } }
  if (v === 'import' && !draft) { const t = host.querySelector('.crm-paste textarea'); if (t) t.focus(); }
}
// f.elements.item 은 메서드라서 namedItem 으로 꺼냄
const formData = f => { const o = {}; FIELDS.forEach(k => { const el = f.elements.namedItem(k); if (el) o[k] = el.value.trim(); }); return o; };

function bind() {
  if (bound) return;
  bound = true;
  const inHost = e => host && host.contains(e.target);
  document.addEventListener('click', e => { if (inHost(e)) onClick(e); });
  document.addEventListener('submit', e => { if (inHost(e)) onSubmit(e); });
  document.addEventListener('input', e => { if (inHost(e) && !e.isComposing) onInput(e); });
  // 한글 조합 중에는 다시 그리지 않고, 조합이 끝나면 한 번 반영
  document.addEventListener('compositionend', e => { if (inHost(e)) onInput(e); });
  document.addEventListener('change', e => { if (inHost(e)) onChange(e); });
  document.addEventListener('keydown', e => { if (inHost(e)) onKey(e); }, true);
  // 크게 보기는 초점이 어디 있든 Esc로 닫음 (패널은 그대로)
  document.addEventListener('keydown', e => { if (gViewer && host && e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); gViewer = null; render(); } }, true);
  // 갤러리 칸에 사진을 끌어다 놓기
  const zone = e => inHost(e) && e.target.closest('[data-gdrop]');
  document.addEventListener('dragover', e => { const z = zone(e); if (z && e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files')) { e.preventDefault(); z.classList.add('over'); } });
  document.addEventListener('dragleave', e => { const z = zone(e); if (z && !z.contains(e.relatedTarget)) z.classList.remove('over'); });
  document.addEventListener('drop', e => { const z = zone(e); if (!z) return; e.preventDefault(); z.classList.remove('over'); galUpload(e.dataTransfer.files); });
}

async function onClick(e) {
  const t = e.target;
  // 갤러리
  if (t.closest('[data-gclose]') && !t.closest('figure img') && !t.closest('a')) { gViewer = null; render(); return; }
  const dt = t.closest('[data-dtab]'); if (dt) { dtab = dt.dataset.dtab; gViewer = null; render(); const b = host.querySelector('.ck-body'); if (b) b.scrollTop = 0; return; }
  const gv = t.closest('[data-gview]'); if (gv) { galView(gv.dataset.gview); return; }
  const gm = t.closest('[data-gmove]'); if (gm) { galOp('move', { fid: gm.dataset.gmove, dir: +gm.dataset.dir }, '순서 바꾸는 중'); return; }
  const gd = t.closest('[data-gdel]');
  if (gd) {
    const x = gallery.find(z => z.id === gd.dataset.gdel);
    if (x && confirm(`“${x.caption || x.name}” 사진을 지울까요? 드라이브 휴지통으로 옮겨지고 고객 포털에서도 바로 빠집니다.`)) galOp('delete', { fid: x.id }, '지우는 중');
    return;
  }
  const ga = t.closest('[data-gpuball]'); if (ga) { const c0 = byId(cur); if (c0) galOp('puball', { cid: c0.id, on: ga.dataset.gpuball === '1' }); return; }
  const fn = t.closest('[data-fillname]');
  if (fn) {   // 같은 전화번호 건의 이름을 이 칸에 채움
    const f = fn.closest('.crm-form'), n = f && f.elements.namedItem('name');
    if (n) { n.value = fn.dataset.fillname; n.setCustomValidity(''); dirty = true; dupHint(f); }
    return;
  }
  const cx = t.closest('[data-cx]'); if (cx) { onCancel(cx.dataset.cx); return; }
  const g = t.closest('[data-go]'); if (g) { go(g.dataset.go); return; }
  // 견적 묶음: 주소를 바꾸면 shell.js 가 견적 패널을 엶
  const qo = t.closest('[data-quote]'); if (qo) { location.hash = '#quote/' + encodeURIComponent(qo.dataset.quote); return; }
  const qn = t.closest('[data-quote-new]'); if (qn) { location.hash = '#quote/new/' + encodeURIComponent(qn.dataset.quoteNew); return; }
  const o = t.closest('[data-open]'); if (o) { go('detail', o.dataset.open); return; }
  const ac = t.closest('[data-accrue]');
  if (ac && !busy) {   // 결제를 다 받은 견적을 적립
    const x = pendingPoints('').find(y => y.q.id === ac.dataset.accrue); if (!x) return;
    await runPoint('add', { name: x.c.name, cid: x.c.id, qid: x.q.id, type: '적립', amount: x.amount, date: ymd(new Date()), memo: `견적 ${x.q.no} 구매 적립 (${Math.round(POINT_RATE * 100)}%)` });
    render(); return;
  }
  const pd = t.closest('[data-pdel]');
  if (pd && !busy) {
    if (ptArmed !== pd.dataset.pdel) { ptArmed = pd.dataset.pdel; render(); return; }
    await runPoint('delete', { id: pd.dataset.pdel }); render(); return;
  }
  const gr = t.closest('[data-group]'); if (gr) { ui.group = gr.dataset.group; saveUi(); render(); return; }
  const st = t.closest('[data-stage]'); if (st) { ui.stage = ui.stage === st.dataset.stage ? '' : st.dataset.stage; render(); return; }
  const tr = t.closest('[data-tier]');
  if (tr) {   // 층위 숫자를 누르면 그 구역으로
    ui.stage = ''; ui.q = ''; if (tr.dataset.tier === 'end') ui.end = true; render();
    const sec = host.querySelector('.ck-group.t-' + tr.dataset.tier);
    if (sec) sec.scrollIntoView({ block: 'start', behavior: 'smooth' });
    return;
  }
  if (t.closest('[data-flag]')) { ui.stage = ''; ui.q = ''; render(); const f = host.querySelector('.crm-row .fl'); if (f) f.closest('li').scrollIntoView({ block: 'center', behavior: 'smooth' }); return; }
  if (t.closest('[data-old]')) { ui.old = true; saveUi(); render(); return; }
  if (t.closest('[data-end]')) { ui.end = true; render(); return; }
  const step = t.closest('[data-step]');
  if (step && view === 'detail') {
    const c = byId(cur), f = host.querySelector('.crm-form'); if (!c || !f || busy) return;
    if (step.dataset.step === END && cxReady()) { if (c.stage !== END) onCancel('form'); return; }   // 바로 바꾸지 않고 취소 접수 칸을 엶
    if (c.stage === END && cxOf(c.id) && !confirm(`취소를 철회하고 '${step.dataset.step}' 단계로 옮길까요? 이 취소로 바꾼 견적 상태와 마일리지 정리도 되돌립니다. 끝낸 고객 포털 공개는 견적에서 다시 공개해야 합니다.`)) return;
    const d = Object.assign({ id: c.id }, formData(f), { stage: step.dataset.step });
    if (await run('update', d)) dirty = false;
    render();
    return;
  }
  if (t.closest('[data-sibling]')) {
    const c = byId(cur); if (!c) return;
    preset = { name: c.name, phone: c.phone || '', info: c.info, group: c.group, owner: c.owner, stage: '문의' };
    view = 'new'; cur = null; dirty = false; render();
    const it = host.querySelector('.crm-form input[name=item]'); if (it) it.focus();
    return;
  }
  if (t.closest('[data-del]')) {
    const c = byId(cur); if (!c) return;
    if (!confirm(`${nameOf(c)}${c.item ? ` (${c.item})` : ''} 건을 지울까요? 기록도 함께 지워집니다. 거래가 끝났거나 취소된 건은 지우지 말고 단계를 '취소'로 두면 기록이 남습니다.`)) return;
    if (await run('delete', { id: c.id })) go('list'); else render();
    return;
  }
  if (t.closest('[data-dback]')) { draft = null; render(); return; }
  if (t.closest('[data-dsave]')) {
    const rows = draft.filter(d => !d.skip).map(d => {
      const ex = d.target && byId(d.target);
      // 기존 고객은 시트에 있던 담당·계약금 등을 지키고 이번 주 내용으로 덮어씀
      // 이름 없이 적은 줄이 기존 건을 가리키면 그 건의 이름·전화번호를 지킴
      return Object.assign({}, ex || { owner: '' }, { id: d.target || '', name: d.name || (ex ? ex.name : ''), phone: d.phone || (ex ? ex.phone || '' : ''), info: d.info, group: d.group, stage: d.stage, memo: d.memo, item: d.item, flag: d.flag, amount: d.amount || (ex ? ex.amount : '') });
    });
    if (!rows.length) return;
    if (await run('bulk', { rows })) { draft = null; pasted = ''; go('list'); } else render();
    return;
  }
  if (t.closest('[data-copy]')) {
    const ta = host.querySelector('.crm-report'); if (!ta) return;
    try { await navigator.clipboard.writeText(ta.value); t.closest('[data-copy]').textContent = '복사했습니다'; }
    catch (er) { ta.focus(); ta.select(); document.execCommand('copy'); t.closest('[data-copy]').textContent = '복사했습니다'; }
  }
}

function onInput(e) {
  const t = e.target;
  if (t.dataset && t.dataset.gcap != null) { dirty = true; return; }   // 사진 설명을 적는 중에는 새로 불러와도 다시 그리지 않음
  if (t.name === 'q' && t.closest('.crm-q')) {
    ui.q = t.value; const pos = t.selectionStart; render();
    const q = host.querySelector('.crm-q input'); if (q) { q.focus(); try { q.setSelectionRange(pos, pos); } catch (er) {} }
    return;
  }
  if (t.classList.contains('crm-pq')) {
    ui.pq = t.value; const pos = t.selectionStart; render();
    const q = host.querySelector('.crm-pq'); if (q) { q.focus(); try { q.setSelectionRange(pos, pos); } catch (er) {} }
    return;
  }
  if (t.closest('.crm-pt-form')) {
    if (t.name === 'amount') { const neg = /^\s*-/.test(t.value), n = t.value.replace(/[^\d]/g, ''); t.value = (neg ? '-' : '') + (n ? (+n).toLocaleString('ko-KR') : ''); }
    return;
  }
  const cf = t.closest('.cx-form');
  if (cf) {
    dirty = true;
    if (t.name === 'recv' || t.name === 'fee') {
      const n = digits(t.value); t.value = n ? (+n).toLocaleString('ko-KR') : '';
      cf.querySelector('[data-cxdue]').textContent = wonFull(cxDue(cf));
      cf.elements.namedItem('fee').setCustomValidity('');
    }
    return;
  }
  if (t.closest('.crm-paste')) { pasted = t.value; return; }
  if (t.closest('.crm-form')) {
    dirty = true;
    const n = t.closest('.crm-form').elements.namedItem('name'); if (n) n.setCustomValidity('');
    if (t.name === 'amount') { const n = t.value.replace(/[^\d]/g, ''); t.value = n ? (+n).toLocaleString('ko-KR') : ''; }
    return;
  }
  const df = t.closest('[data-dfield]');
  if (df && draft) { const i = +t.closest('[data-i]').dataset.i; draft[i][df.dataset.dfield] = t.value; }
}

function onChange(e) {
  const t = e.target;
  if (t.name === 'gup' && t.files) { galUpload(t.files); t.value = ''; return; }
  if (t.dataset && t.dataset.cxstep) {
    const c = byId(cur), x = c && cxOf(c.id), k = t.dataset.cxstep, on = t.checked; if (!x || busy) return;
    flushForm(c).then(async ok => { if (ok) { dirty = false; await runCancel('step', { id: x.id, k, on }); } render(); });
    return;
  }
  if (t.dataset && t.dataset.gpub) { galOp('pub', { fid: t.dataset.gpub, on: t.checked }); return; }
  if (t.dataset && t.dataset.gcap != null) {
    const x = gallery.find(z => z.id === t.dataset.gcap), v = t.value.replace(/\s+/g, ' ').trim();
    dirty = false;
    if (x && v !== (x.caption || '')) { x.caption = v; galOp('caption', { fid: x.id, text: v }); }
    return;
  }
  const k = t.closest('[data-dkeep]');
  if (k && draft) { draft[+k.dataset.dkeep].skip = !k.checked; render(); return; }
  const df = t.closest('select[data-dfield]');
  if (df && draft) {
    const i = +t.closest('[data-i]').dataset.i, d = draft[i];
    d[df.dataset.dfield] = t.value;
    if (df.dataset.dfield === 'target') { const ex = byId(t.value); if (ex && ex.item) d.item = ex.item; render(); }
    return;
  }
  if (t.closest('.crm-form')) {
    dirty = true;
    if (t.name === 'phone') { t.value = fmtPhone(t.value); dupHint(t.closest('.crm-form')); }
  }
}

/** 전화번호를 적으면 같은 번호의 다른 건을 알려주고, 이름 칸이 비어 있으면 그 이름으로 채울 수 있게 */
function dupHint(f) {
  const el = f && f.querySelector('[data-dup]'); if (!el) return;
  const ph = f.elements.namedItem('phone'), nm = f.elements.namedItem('name');
  const d = digits(ph && ph.value);
  const list = d.length >= 7 ? customers.filter(x => x.id !== (view === 'detail' ? cur : '') && digits(x.phone) === d) : [];
  if (!list.length) { el.hidden = true; el.innerHTML = ''; return; }
  const names = [...new Set(list.map(x => x.name).filter(Boolean))];
  el.hidden = false;
  el.innerHTML = `같은 전화번호의 건 ${list.map(x => `<button type="button" data-open="${esc(x.id)}">${esc(nameOf(x))}${x.item ? ' · ' + esc(x.item) : ''} (${esc(stName(x.stage))})</button>`).join('')}`
    + (nm && !nm.value.trim() && names.length ? names.map(n => `<button type="button" class="fill" data-fillname="${esc(n)}">이름을 ${esc(n)}(으)로 채우기</button>`).join('') : '');
}

async function onSubmit(e) {
  e.preventDefault();
  const f = e.target;
  if (busy) return;
  if (f.classList.contains('crm-paste')) {
    pasted = f.elements.text.value;
    const d = parseReport(pasted);
    if (!d.length) { msg = '"이름 : 내용" 형식의 줄을 찾지 못했습니다'; render(); return; }
    msg = ''; draft = d; render();
    return;
  }
  if (f.classList.contains('crm-pt-form')) {
    const c = byId(cur); if (!c) return;
    const v = k => (f.elements.namedItem(k) || {}).value || '';
    const ok = await runPoint('add', { name: c.name, cid: c.id, type: v('type'), amount: v('amount'), date: v('date'), memo: v('memo').trim(), expire: v('type') === '적립' ? v('expire') : '' });
    render();
    if (ok) { const a = host.querySelector('.crm-pt-form [name=amount]'); if (a) a.focus(); }
    return;
  }
  if (f.classList.contains('cx-form')) {
    const c = byId(cur); if (!c) return;
    const v = k => f.elements.namedItem(k).value, fee = f.elements.namedItem('fee');
    if (+digits(v('fee')) > +digits(v('recv'))) { fee.setCustomValidity('공제액이 받은 금액보다 큽니다'); fee.reportValidity(); return; }
    const d = { reason: v('reason'), detail: v('detail'), reqAt: v('reqAt'), method: v('method'), owner: v('owner'), recv: digits(v('recv')), fee: digits(v('fee')) };
    const x = cxOf(c.id);
    // 실패하면 적은 내용을 잃지 않게 칸을 그대로 되살림
    const ok = await flushForm(c) && await runCancel(x ? 'update' : 'open', Object.assign(x ? { id: x.id } : { cid: c.id }, d));
    if (ok) { cxEdit = false; dirty = false; }
    render();
    if (!ok) { const nf = host.querySelector('.cx-form'); if (nf) { Object.keys(d).forEach(k => { nf.elements.namedItem(k).value = k === 'recv' || k === 'fee' ? (+d[k] || 0).toLocaleString('ko-KR') : d[k]; }); nf.querySelector('[data-cxdue]').textContent = wonFull(cxDue(nf)); } }
    return;
  }
  if (f.classList.contains('crm-form')) {
    const d = formData(f);
    if (!d.name && !digits(d.phone) && !d.info) {
      const n = f.elements.namedItem('name');
      n.setCustomValidity('고객명이나 전화번호 중 하나는 적어 주세요 (이름을 모르면 전화번호나 고객 정보만 적어도 됩니다)'); n.reportValidity();
      return;
    }
    if (view === 'new') {
      const id = await run('add', d);
      if (id) { preset = null; go('detail', id === true ? (customers[customers.length - 1] || {}).id : id); } else render();
    } else {
      const prev = byId(cur), wasNameless = prev && !prev.name, id0 = cur;
      if (await run('update', Object.assign({ id: cur }, d))) {
        dirty = false;
        // 이름 미확인이던 건에 이름을 적으면, 같은 전화번호로 남은 이름 미확인 건에도 채울지 물음
        const pd = digits(fmtPhone(d.phone));
        const sib = wasNameless && d.name && pd.length >= 7 ? customers.filter(x => x.id !== id0 && !x.name && digits(x.phone) === pd) : [];
        if (sib.length && confirm(`같은 전화번호(${fmtPhone(d.phone)})의 이름 미확인 건 ${sib.length}개에도 '${d.name.trim()}' 이름을 적을까요?`)) {
          await run('bulk', { rows: sib.map(x => Object.assign({}, x, { name: d.name })) });
        }
      }
      render();
    }
  }
}

function onKey(e) {
  if (e.key === 'Enter' && e.target.dataset && e.target.dataset.gcap != null) { e.preventDefault(); e.target.blur(); return; }
  if (e.key !== 'Escape') return;
  // 목록 밖이면 목록으로, 찾기 칸에 글이 있으면 지움. 목록에서는 패널 닫기(shell.js)
  if (e.target.matches('.crm-q input') && e.target.value) { e.stopPropagation(); if (e.target.classList.contains('crm-pq')) ui.pq = ''; else ui.q = ''; render(); return; }
  if (view !== 'list') { e.stopPropagation(); if (view === 'import' && draft) { draft = null; render(); } else go('list'); }
}

document.addEventListener('visibilitychange', () => { if (!document.hidden && started && shared()) load(); });
setInterval(() => { if (!document.hidden && started && shared() && !busy) load(); }, POLL_MS);

// ─────────── 공개 ───────────
window.MYRUBI_CRM = {
  /** 로그인 뒤 호출. 첫 화면 오른쪽 요약을 그리고 목록을 불러옴 */
  start(summary) {
    summaryEl = summary || summaryEl;
    if (summaryEl && !summaryEl.dataset.bound) {
      summaryEl.dataset.bound = '1';
      summaryEl.addEventListener('click', e => {
        const o = e.target.closest('[data-copen]'); if (!o) return;
        if (typeof window.MYRUBI_CRM.onOpen === 'function') window.MYRUBI_CRM.onOpen(o.dataset.copen || '');
      });
    }
    started = true;
    if (shared()) { const c = readJson(K_CACHE(), null); if (c) { customers = c.customers || []; logs = c.logs || []; quotes = c.quotes || []; points = c.points || []; gallery = c.gallery || []; cancels = c.cancels || null; } }
    else readLocal();
    render(); load();
  },
  /** 패널 안에 붙이기. id 를 주면 그 고객을 바로 엶, 층위 key(inq·end·buy·done·flag)면 그 구역으로 */
  mount(el, arg) {
    host = el; bind();
    view = 'list'; cur = null; dirty = false; draft = null; msg = ''; dtab = 'info'; gViewer = null; cxEdit = false;
    // 'ID/gallery' 면 그 고객의 갤러리 탭
    const isSec = k => k === 'end' || k === 'flag' || TIERS.some(t => t.key === k);
    const sub = String(arg || '').split('/');
    if (sub[1] === 'gallery') { arg = sub[0]; dtab = 'gallery'; }
    if (arg === 'points' || arg === 'cancel') { view = arg; }
    else if (arg && byId(arg)) { view = 'detail'; cur = arg; }
    else if (arg && !isSec(arg)) { view = 'detail'; cur = arg; }   // 아직 안 불러온 고객 id
    render();
    if (arg && isSec(arg)) {
      // 그 사이 다시 그려질 수 있어 누를 때 버튼을 찾음
      setTimeout(() => { const b = host && host.querySelector(arg === 'flag' ? '[data-flag]' : `[data-tier="${arg}"]`); if (b) b.click(); }, 30);
    }
    if (started) load();
  },
  unmount() { host = null; dirty = false; draft = null; },
  show(arg) { if (host) this.mount(host, arg); },
  /** 요약 칸에서 눌렀을 때 패널을 여는 함수 (shell.js 가 넣음) */
  onOpen: null,
  // 확인용
  _parse: parseReport, _week: weekOf,
};
})();
