// My Rubi 프로젝트
// 프로젝트 목록 → 프로젝트 하나를 열면 세부 항목. 세부 항목은 체크리스트의 줄이라서 담당 멤버의 체크리스트에도 그대로 보임
// 데이터는 assets/checklist.js(window.MYRUBI_CHECK)가 불러오고 저장함. 이 파일은 화면만 그림
// 프로젝트와 그 항목은 모든 직원에게 공개 (권오현·권오륜의 개인 항목 숨김과 별개)
// 담당은 여러 명. 끝냄은 항목 하나에 한 번 (담당 중 누가 체크해도 모두에게 끝남으로 보임)
(() => {
'use strict';

const C = () => window.MYRUBI_CHECK;
const K_UI = 'myrubi.projects.ui';
const ALL = '*';
const STATUS = { active: '진행 중', hold: '보류', done: '완료' };
const STATUS_ORDER = ['active', 'hold', 'done'];

const ls = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} },
};
const esc = t => String(t == null ? '' : t).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pad = n => String(n).padStart(2, '0');
const ymd = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const fmtDay = s => { const m = String(s || '').match(/^\d{4}-(\d{2})-(\d{2})/); return m ? `${+m[1]}/${+m[2]}` : ''; };
/** 마감까지 남은 날 (지나면 음수) */
const daysLeft = s => Math.round((new Date(s + 'T00:00') - new Date(ymd(new Date()) + 'T00:00')) / 864e5);
function dueLabel(s, closed) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(s || ''))) return { t: '', late: false };
  if (closed) return { t: '마감 ' + fmtDay(s), late: false };
  const d = daysLeft(s);
  return { t: `${fmtDay(s)} · ${d === 0 ? 'D-day' : d > 0 ? 'D-' + d : -d + '일 지남'}`, late: d < 0 };
}

let host = null, summaryEl = null, bound = false;
let pid = null;            // 열려 있는 프로젝트 (없으면 목록)
let editItem = null;       // 고치는 중인 항목 id
let editProj = false;      // 프로젝트 정보 고치는 중
let editPick = [];         // 항목 고치기의 담당
let editLeads = [];        // 프로젝트 고치기의 책임자 (여러 명)
let draft = '';            // 항목 추가 칸에 적던 글 (다시 그려도 남게)
let localMsg = '';
// 이미지 (구글 드라이브, Apps Script 를 거쳐서만 읽음)
const thumbs = new Map();  // 이미지 ID → 미리보기 data URL ('' 이면 못 불러옴)
const thumbWait = new Set();
let imgBusy = '';          // 올리는 중 안내 글
let imgMsg = '';
let viewer = null;         // { id, name, url } 크게 보기
let repTarget = '';        // 바꾸기 대상 이미지 ID
const IMG_MAX = 20 * 1024 * 1024;
// 파일 (2026-12-20 메모 자리에 넣음). PDF·엑셀 등 어떤 형식이든, 같은 드라이브 폴더에 저장
let fileBusy = '';
let fileMsg = '';
const FILE_MAX = 200 * 1024 * 1024;
const FILE_CHUNK = 8 * 1024 * 1024;  // 조각 크기 (256KB 배수여야 드라이브가 받음)
const ui = Object.assign({ filter: {}, pick: {} }, (() => { try { return JSON.parse(ls.get(K_UI)) || {}; } catch (e) { return {}; } })());
const saveUi = () => ls.set(K_UI, JSON.stringify(ui));

// ─────────── 데이터 ───────────
const D = () => C() ? C().data() : { items: [], projects: [], hide: [], busy: false, msg: '', shared: false, started: false };
const done = it => C().isDone(it);
const byOrder = (a, b) => (a.order - b.order) || String(a.createdAt).localeCompare(String(b.createdAt));
const itemsOf = id => D().items.filter(it => it.project === id).sort(byOrder);
const projOf = id => D().projects.find(p => p.id === id);
function stat(id) {
  const l = itemsOf(id), d = l.filter(done).length;
  return { done: d, total: l.length, left: l.length - d, pct: l.length ? Math.round(d / l.length * 100) : 0 };
}
/** 정렬: 마감일 있는 것 먼저(가까운 순), 그다음 만든 순 */
const sortP = list => list.slice().sort((a, b) => {
  if (!!a.due !== !!b.due) return a.due ? -1 : 1;
  if (a.due && b.due && a.due !== b.due) return a.due.localeCompare(b.due);
  return byOrder(a, b);
});
const members = () => C() ? C().allMembers() : [];
const busy = () => D().busy;
const run = (op, d, kind) => C().run(op, d, kind);

// ─────────── 화면 ───────────
/**
 * 설명 (2026-12-20 접는 칸 추가): '## 제목' 줄부터 다음 '## ' 줄 전까지를 접고 펴는 칸 하나로 보여줌.
 * 첫 '## ' 줄 앞의 글은 지금처럼 본문으로. 칸은 처음엔 접혀 있고, 펼친 칸은 다시 그려도 그대로 둠.
 */
const descOpen = new Set();  // '프로젝트ID:칸 번호'
function descHtml(p) {
  const intro = [], secs = [];
  let cur = null;
  String(p.desc || '').split('\n').forEach(l => {
    const m = l.match(/^##\s+(.+)$/);
    if (m) { cur = { t: m[1].trim(), b: [] }; secs.push(cur); } else (cur ? cur.b : intro).push(l);
  });
  const txt = a => a.join('\n').replace(/^\s*\n/, '').replace(/\s+$/, '');
  const i = txt(intro);
  let h = i ? `<p class="pj-desc">${esc(i)}</p>` : '';
  if (secs.length) h += `<div class="pj-acc">${secs.map((s, n) => {
    const b = txt(s.b);
    return `<details data-dsec="${esc(p.id)}:${n}"${descOpen.has(p.id + ':' + n) ? ' open' : ''}><summary>${esc(s.t)}</summary>${b ? `<div class="pj-acc-b">${esc(b)}</div>` : ''}</details>`;
  }).join('')}</div>`;
  return h;
}
function syncHash() {
  if (!host) return;
  try { history.replaceState(null, '', '#project' + (pid ? '/' + encodeURIComponent(pid) : '')); } catch (e) {}
}

function render() {
  renderSummary();
  if (!host) return;
  if (pid && !projOf(pid) && D().started && !busy()) { pid = null; editProj = false; editItem = null; }
  syncHash();
  // 추가 칸에 쓰던 중이면 다시 그린 뒤 커서 자리를 되살림
  const ae = document.activeElement;
  const refocus = ae && host.contains(ae) && ae.name === 'text' && ae.closest('.pj-addf') ? ae.selectionStart : null;
  const d = D();
  const body = pid ? detailHtml(projOf(pid)) : listHtml();
  const m = localMsg || d.msg;
  const foot = m ? `<p class="ck-msg err" role="status">${esc(m)}</p>` : !d.shared ? '<p class="ck-msg">이 브라우저에만 저장됩니다</p>' : '';
  host.innerHTML = `<div class="ck pj"><div class="ck-body">${body}</div>${foot}</div>`;
  if (refocus != null) {
    const inp = host.querySelector('.pj-addf input[name=text]');
    if (inp) { inp.focus(); try { inp.setSelectionRange(refocus, refocus); } catch (e) {} }
  }
}

function listHtml() {
  const ps = D().projects;
  const secs = STATUS_ORDER.map(st => {
    const list = sortP(ps.filter(p => p.status === st));
    if (!list.length && st !== 'active') return '';
    const rows = list.map(p => {
      const s = stat(p.id), du = dueLabel(p.due, st === 'done');
      return `<li><button class="pj-row" data-open="${esc(p.id)}">
        <span class="nm">${esc(p.name)}</span>
        <span class="ld">${esc((p.leads || []).join(' · '))}</span>
        <span class="du${du.late ? ' late' : ''}">${esc(du.t)}</span>
        <span class="ct">${s.total ? `${s.done}/${s.total}` : '항목 없음'}</span>
        <span class="ck-bar" aria-hidden="true"><i style="width:${s.pct}%"></i></span>
      </button></li>`;
    }).join('');
    const add = st === 'active' ? `<form class="ck-add pj-newp" autocomplete="off">
        <span class="box" aria-hidden="true"></span>
        <input name="name" placeholder="새 프로젝트 이름" aria-label="새 프로젝트 이름" maxlength="60" enterkeyhint="done">
      </form>` : '';
    return `<section class="ck-group pj-sec" data-status="${st}">
      <h2 class="sec-h ko"><span>${STATUS[st]}</span><span class="n">${list.length || ''}</span></h2>
      ${list.length ? `<ol class="pj-rows">${rows}</ol>` : '<p class="ck-none">진행 중인 프로젝트가 없습니다. 아래에 이름을 적고 Enter를 누르면 만들어집니다.</p>'}
      ${add}
    </section>`;
  }).join('');
  return secs;
}

function pickHtml(sel, attr) {
  return `<div class="pj-pick" role="group" aria-label="담당">${members().map(m =>
    `<button type="button" ${attr}="${esc(m)}" aria-pressed="${sel.includes(m)}">${esc(m)}</button>`).join('')}</div>`;
}
/** 추가 칸의 담당: 멤버 거르기를 골라 두었으면 그 사람, 아니면 마지막으로 고른 사람들, 처음이면 나 */
function addPick() {
  const f = ui.filter[pid];
  if (f && f !== ALL) return [f];
  // 한 번이라도 골랐으면 (모두 뺀 상태 포함) 그대로
  if (Array.isArray(ui.pick[pid])) return ui.pick[pid].filter(m => members().includes(m));
  const me = C().me();
  return members().includes(me) ? [me] : [];
}

function detailHtml(p) {
  if (!p) return '<p class="ck-none">프로젝트를 불러오는 중입니다.</p>';
  const s = stat(p.id), closed = p.status === 'done', du = dueLabel(p.due, closed);
  const all = itemsOf(p.id);
  const inProj = members().filter(m => all.some(it => it.owners.includes(m)));
  const filter = inProj.includes(ui.filter[p.id]) ? ui.filter[p.id] : ALL;
  const shown = (filter === ALL ? all : all.filter(it => it.owners.includes(filter)))
    .sort((a, b) => (done(a) !== done(b)) ? (done(a) ? 1 : -1) : byOrder(a, b));
  const meta = [STATUS[p.status], (p.leads || []).length ? '책임 ' + (p.leads || []).join(' · ') : '', du.t ? `<span class="${du.late ? 'late' : ''}">마감 ${esc(du.t)}</span>` : '', s.total ? `${s.done}/${s.total} 끝냄` : '']
    .filter(Boolean).map(x => x.startsWith('<') ? x : esc(x)).join('<i class="dot">·</i>');

  const head = `<div class="pj-head">
    <button class="pj-back" data-back><span aria-hidden="true">←</span> 프로젝트 목록</button>
    <div class="pj-ttl"><h2>${esc(p.name)}</h2>${editProj ? '' : '<button class="pj-btn" data-pedit>고치기</button>'}</div>
    <p class="pj-meta">${meta}</p>
    ${p.desc && !editProj ? descHtml(p) : ''}
    ${editProj ? '' : filesHtml(p)}
    <span class="ck-bar pj-bar" aria-hidden="true"><i style="width:${s.pct}%"></i></span>
  </div>`;

  const form = editProj ? `<form class="pj-form" autocomplete="off">
    <label><span>이름</span><input name="name" value="${esc(p.name)}" maxlength="60" required></label>
    <div class="wide pj-lead"><span>책임자 <small>여러 명 고를 수 있음</small></span>${pickHtml(editLeads, 'data-lpick')}</div>
    <label><span>마감일</span><input type="date" name="due" value="${esc(p.due)}"></label>
    <label><span>상태</span><select name="status">${STATUS_ORDER.map(k => `<option value="${k}"${p.status === k ? ' selected' : ''}>${STATUS[k]}</option>`).join('')}</select></label>
    <label class="wide"><span>설명</span><textarea name="desc" rows="5" maxlength="2000" placeholder="이 프로젝트가 무엇이고 왜 하는지&#10;&#10;## 로 시작하는 줄은 접고 펴는 칸의 제목이 됩니다">${esc(p.desc)}</textarea><small class="pj-hint">줄 맨 앞에 <b>## 제목</b>을 쓰면 그 아래 글이 다음 ## 줄까지 한 칸으로 접힙니다 · 2000자까지</small></label>
    <div class="pj-fbtn"><button type="submit" class="pri">저장</button><button type="button" data-pcancel>취소</button><button type="button" class="danger" data-pdel>프로젝트 지우기</button></div>
  </form>` : '';

  const tabs = inProj.length > 1 ? `<div class="ck-tabs pj-filter" role="tablist" aria-label="담당 멤버로 거르기">${[ALL, ...inProj].map(m => {
    const l = m === ALL ? all : all.filter(it => it.owners.includes(m));
    return `<button class="ck-tab" role="tab" data-filter="${esc(m)}" aria-selected="${filter === m}"><span class="nm">${m === ALL ? '전체' : esc(m)}</span><span class="ct">${l.filter(done).length}/${l.length}</span></button>`;
  }).join('')}</div>` : '';

  const pick = addPick();
  const rows = shown.map(it => itemHtml(it)).join('');
  const finished = s.total && !s.left && !closed
    ? `<p class="pj-alldone">모든 항목을 끝냈습니다.<button class="pj-btn" data-complete>완료로 옮기기</button></p>` : '';
  return `${head}${form}${imagesHtml(p)}${tabs}
    <section class="ck-group">
      <h2 class="sec-h ko"><span>세부 항목<small>할 일을 적고 담당 멤버를 고르세요</small></span><span class="n">${shown.length ? `${shown.filter(done).length}/${shown.length}` : ''}</span></h2>
      <ol class="ck-rows">${rows}</ol>
      ${!all.length ? '<p class="ck-none">아직 세부 항목이 없습니다. 할 일을 적고 담당을 고른 뒤 Enter를 누르세요.</p>' : ''}
      <form class="ck-add pj-addf" autocomplete="off">
        <span class="box" aria-hidden="true"></span>
        <input name="text" value="${esc(draft)}" placeholder="할 일 추가" aria-label="세부 항목 추가" maxlength="200" enterkeyhint="done">
        ${pickHtml(pick, 'data-pick')}
      </form>
    </section>${finished}`;
}

// ─────────── 파일 ───────────
const fmtSize = n => !n ? '' : n < 1024 ? n + 'B' : n < 1048576 ? Math.round(n / 1024) + 'KB' : (n / 1048576).toFixed(1) + 'MB';
function filesHtml(p) {
  if (!D().shared) return '';
  const list = p.files || [];
  const rows = list.map(f => `<li class="pj-file">
      <button class="nm" data-fget="${esc(f.id)}" title="내려받기">${esc(f.name)}</button>
      <span class="by">${esc([fmtSize(f.size), f.by, fmtDay(f.at)].filter(Boolean).join(' · '))}</span>
      <button class="x" data-fdel="${esc(f.id)}"${fileBusy ? ' disabled' : ''} aria-label="지우기">지우기</button>
    </li>`).join('');
  return `<div class="pj-files" data-fdrop>
    <span class="lb">파일</span>
    ${list.length ? `<ul>${rows}</ul>` : ''}
    <div class="pj-fup">
      <label class="pj-btn${fileBusy ? ' off' : ''}">파일 올리기<input type="file" name="fup" multiple hidden${fileBusy ? ' disabled' : ''}></label>
      ${fileBusy ? `<span class="st">${esc(fileBusy)}</span>` : fileMsg ? `<span class="st err">${esc(fileMsg)}</span>` : `<span class="st">${list.length ? '' : 'PDF, 엑셀, 문서 등. '}여기로 끌어다 놓아도 올라갑니다 · 하나에 200MB까지</span>`}
    </div>
  </div>`;
}

async function fileUpload(files) {
  const p = projOf(pid); if (!p || fileBusy) return;
  const list = Array.from(files || []);
  if (!list.length) return;
  fileMsg = '';
  let n = 0;
  for (const f of list) {
    if (f.size > FILE_MAX) { fileMsg = `${f.name}: 파일 하나는 200MB까지 올릴 수 있습니다`; continue; }
    if (!f.size) { fileMsg = `${f.name}: 빈 파일입니다`; continue; }
    const head = `올리는 중 ${n + 1}/${list.length} · ${f.name}`;
    fileBusy = head; render();
    try {
      const mime = f.type || 'application/octet-stream';
      const st = await window.MR.post({ action: 'projfile', op: 'start', project: p.id, name: f.name, mime, size: f.size });
      let fid = '';
      for (let off = 0; off < f.size; off += FILE_CHUNK) {
        if (f.size > FILE_CHUNK) { fileBusy = `${head} · ${Math.round(off / f.size * 100)}%`; render(); }
        const data = (await readUrl(f.slice(off, off + FILE_CHUNK))).replace(/^data:[^,]*,/, '');
        const r = await window.MR.post({ action: 'projfile', op: 'chunk', upload: st.upload, offset: off, total: f.size, data });
        if (r.done) fid = r.fid;
      }
      if (!fid) throw new Error('드라이브에서 파일을 받지 못했습니다');
      C().apply(await window.MR.post({ action: 'projfile', op: 'add', project: p.id, fid }));
      n++;
    } catch (e) {
      fileMsg = /unknown (action|op)/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 파일을 올릴 수 있습니다' : `${f.name}: 올리지 못했습니다. ${e.message}`;
      break;
    }
  }
  fileBusy = ''; render();
}

async function fileDelete(fid) {
  const p = projOf(pid); if (!p || fileBusy) return;
  fileBusy = '지우는 중'; fileMsg = ''; render();
  try { C().apply(await window.MR.post({ action: 'projfile', op: 'delete', project: p.id, fid })); }
  catch (e) { fileMsg = '지우지 못했습니다. ' + e.message; }
  fileBusy = ''; render();
}

async function fileGet(fid) {
  const p = projOf(pid); if (!p || fileBusy) return;
  const f = (p.files || []).find(x => x.id === fid); if (!f) return;
  fileBusy = `${f.name} 받는 중`; fileMsg = ''; render();
  try {
    // 8MB씩 받아 붙임
    const parts = []; let off = 0, size = 1, mime = f.mime || 'application/octet-stream';
    while (off < size) {
      const j = await window.MR.get({ action: 'projfile', project: p.id, fid, offset: off });
      if (j.file.url) { parts.push(await (await fetch(j.file.url)).blob()); break; }  // 예전 Code.gs
      size = j.file.size; mime = j.file.mime || mime;
      const bin = atob(j.file.data), u8 = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
      if (!u8.length) break;
      parts.push(u8); off += u8.length;
      if (size > FILE_CHUNK) { fileBusy = `${f.name} 받는 중 · ${Math.round(off / size * 100)}%`; render(); }
    }
    const blob = new Blob(parts, { type: mime });
    const u = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = u; a.download = f.name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(u), 60000);
  } catch (e) { fileMsg = /unknown action/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 파일을 받을 수 있습니다' : '내려받지 못했습니다. ' + e.message; }
  fileBusy = ''; render();
}

// ─────────── 이미지 ───────────
function imagesHtml(p) {
  const list = p.images || [];
  if (!D().shared) return '';
  loadThumbs(p);
  const cells = list.map((im, i) => {
    const t = thumbs.get(im.id);
    const pic = t ? `<img src="${esc(t)}" alt="${esc(im.name)}" loading="lazy">` : `<span class="ph">${t === '' ? '미리보기 없음' : '불러오는 중'}</span>`;
    return `<li class="pj-img" data-fid="${esc(im.id)}">
      <button class="th" data-iview="${esc(im.id)}" title="크게 보기">${pic}</button>
      <span class="nm" title="${esc(im.name)}">${esc(im.name)}</span>
      <span class="by">${esc([im.by, fmtDay(im.at)].filter(Boolean).join(' · '))}</span>
      <span class="ac">
        <button data-irep="${esc(im.id)}"${imgBusy ? ' disabled' : ''}>바꾸기</button>
        <button data-imove="${esc(im.id)}" data-dir="-1"${i === 0 || imgBusy ? ' disabled' : ''} aria-label="앞으로">←</button>
        <button data-imove="${esc(im.id)}" data-dir="1"${i === list.length - 1 || imgBusy ? ' disabled' : ''} aria-label="뒤로">→</button>
        <button data-idel="${esc(im.id)}" class="danger"${imgBusy ? ' disabled' : ''}>지우기</button>
      </span>
    </li>`;
  }).join('');
  const box = viewer ? `<div class="pj-viewer" data-vclose>
      <figure><img src="${esc(viewer.url)}" alt="${esc(viewer.name)}">
      <figcaption><span>${esc(viewer.name)}</span><a class="pj-btn" href="${esc(viewer.url)}" download="${esc(viewer.name)}">내려받기</a><button class="pj-btn" data-vclose>닫기</button></figcaption></figure>
    </div>` : '';
  return `<section class="ck-group pj-imgs" data-idrop>
    <h2 class="sec-h ko"><span>이미지<small>배너, 상품 사진 등. 여기로 끌어다 놓아도 올라갑니다</small></span><span class="n">${list.length || ''}</span></h2>
    ${list.length ? `<ul class="pj-igrid">${cells}</ul>` : '<p class="ck-none">아직 올린 이미지가 없습니다.</p>'}
    <div class="pj-iup">
      <label class="pj-btn${imgBusy ? ' off' : ''}">이미지 올리기<input type="file" name="iup" accept="image/*" multiple hidden${imgBusy ? ' disabled' : ''}></label>
      <input type="file" name="irep" accept="image/*" hidden>
      ${imgBusy ? `<span class="st">${esc(imgBusy)}</span>` : imgMsg ? `<span class="st err">${esc(imgMsg)}</span>` : ''}
    </div>
    ${box}
  </section>`;
}

function loadThumbs(p) {
  const need = (p.images || []).map(im => im.id).filter(id => !thumbs.has(id) && !thumbWait.has(id));
  if (!need.length) return;
  need.forEach(id => thumbWait.add(id));
  window.MR.get({ action: 'projimg', op: 'thumbs', project: p.id, ids: need.join(',') })
    .then(j => { need.forEach(id => thumbs.set(id, (j.thumbs || {})[id] || '')); })
    .catch(e => { need.forEach(id => thumbs.set(id, '')); imgMsg = /unknown action/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 이미지를 쓸 수 있습니다' : '미리보기를 불러오지 못했습니다. ' + e.message; })
    .finally(() => { need.forEach(id => thumbWait.delete(id)); if (!editItem && !editProj) render(); });
}

const readUrl = f => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error('파일을 읽지 못했습니다')); r.readAsDataURL(f); });
/** 가로 640px 미리보기 JPEG. 브라우저가 못 여는 형식(HEIC 등)이면 빈 값 */
function makeThumb(url) {
  return new Promise(ok => {
    const im = new Image();
    im.onload = () => {
      try {
        const k = Math.min(1, 640 / (im.naturalWidth || 640));
        const c = document.createElement('canvas');
        c.width = Math.max(1, Math.round(im.naturalWidth * k)); c.height = Math.max(1, Math.round(im.naturalHeight * k));
        const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0, c.width, c.height);
        ok({ thumb: c.toDataURL('image/jpeg', 0.82), w: im.naturalWidth, h: im.naturalHeight });
      } catch (e) { ok({ thumb: '', w: 0, h: 0 }); }
    };
    im.onerror = () => ok({ thumb: '', w: 0, h: 0 });
    im.src = url;
  });
}

async function upload(files, replaceId) {
  const p = projOf(pid); if (!p || imgBusy) return;
  const list = Array.from(files || []).filter(f => /^image\//.test(f.type));
  if (!list.length) { imgMsg = '이미지 파일만 올릴 수 있습니다'; render(); return; }
  imgMsg = '';
  let done = 0;
  for (const f of replaceId ? list.slice(0, 1) : list) {
    if (f.size > IMG_MAX) { imgMsg = `${f.name}: 한 장은 20MB까지 올릴 수 있습니다`; continue; }
    imgBusy = replaceId ? `${f.name} 바꾸는 중` : `올리는 중 ${done + 1}/${list.length} · ${f.name}`; render();
    try {
      const data = await readUrl(f);
      const t = await makeThumb(data);
      const j = await window.MR.post({ action: 'projimg', op: replaceId ? 'replace' : 'add', project: p.id, fid: replaceId || '', name: f.name, mime: f.type, data, thumb: t.thumb, w: t.w, h: t.h });
      if (j.saved) thumbs.set(j.saved, t.thumb || '');
      C().apply(j);
      done++;
    } catch (e) {
      imgMsg = /unknown action/.test(e.message) ? 'Apps Script를 새 버전으로 배포해야 이미지를 올릴 수 있습니다' : `${f.name}: 올리지 못했습니다. ${e.message}`;
      break;
    }
  }
  imgBusy = ''; render();
}

async function imgOp(op, fid, extra) {
  const p = projOf(pid); if (!p || imgBusy) return;
  imgBusy = op === 'delete' ? '지우는 중' : '순서 바꾸는 중'; imgMsg = ''; render();
  try { C().apply(await window.MR.post(Object.assign({ action: 'projimg', op, project: p.id, fid }, extra || {}))); if (op === 'delete') thumbs.delete(fid); }
  catch (e) { imgMsg = '저장하지 못했습니다. ' + e.message; }
  imgBusy = ''; render();
}

async function view(fid) {
  const p = projOf(pid); if (!p) return;
  const im = (p.images || []).find(x => x.id === fid); if (!im) return;
  // 미리보기를 먼저 크게 띄우고, 원본이 오면 바꿔 끼움
  viewer = { id: fid, name: im.name, url: thumbs.get(fid) || '' }; render();
  try {
    const j = await window.MR.get({ action: 'projimg', op: 'full', project: p.id, fid });
    if (viewer && viewer.id === fid) { viewer.url = j.image.url; render(); }
  } catch (e) { imgMsg = '원본을 불러오지 못했습니다. ' + e.message; render(); }
}

/** 주소만 붙여 넣었을 때 제목으로 쓸 이름: 사이트 이름 (예: docs.google.com) */
function linkName(u) { try { return new URL(u).hostname.replace(/^www\./, ''); } catch (e) { return u.slice(0, 60); } }

function itemHtml(it) {
  const d = done(it);
  if (editItem === it.id) {
    return `<li class="ck-row edit"><form class="ck-edit pj-iedit" data-id="${esc(it.id)}" autocomplete="off">
      <input name="text" value="${esc(it.text)}" aria-label="내용" maxlength="200">
      <button type="submit" class="pri">저장</button><button type="button" data-icancel>취소</button>
      <input name="link" class="pj-link-in" value="${esc(it.link || '')}" placeholder="링크 (https://…) · 넣으면 제목을 눌러 바로 엽니다" aria-label="링크" maxlength="500" inputmode="url" spellcheck="false">
      ${pickHtml(editPick, 'data-epick')}
    </form></li>`;
  }
  const meta = d ? [C().fmtDone(it.doneAt), it.doneBy].filter(Boolean).join(' · ') : '';
  return `<li class="ck-row pj-item${d ? ' done' : ''}" data-id="${esc(it.id)}">
    <label class="ck-chk"><input type="checkbox" data-toggle="${esc(it.id)}"${d ? ' checked' : ''}${busy() ? ' disabled' : ''} aria-label="${esc(it.text)}"><span class="box" aria-hidden="true"></span></label>
    <span class="tx">${it.link ? `<a class="pj-lnk" href="${esc(it.link)}" target="_blank" rel="noopener noreferrer" title="${esc(it.link)}">${esc(it.text)}<svg class="i" aria-hidden="true"><use href="#i-ext"/></svg><span class="sr">(새 창에서 열림)</span></a>` : esc(it.text)}<span class="ow">${esc(it.owners.join(' · '))}</span></span>
    <span class="mt">${esc(meta)}</span>
    <button class="ck-more" data-more="${esc(it.id)}" aria-label="더 보기" title="고치기, 순서, 지우기">···</button>
  </li>`;
}

// ─────────── 오른쪽 요약 ───────────
function renderSummary() {
  if (!summaryEl) return;
  const d = D();
  const list = sortP(d.projects.filter(p => p.status === 'active'));
  if (!d.started || !list.length) { summaryEl.classList.add('hidden'); return; }
  summaryEl.classList.remove('hidden');
  const rows = list.slice(0, 5).map(p => {
    const s = stat(p.id), du = dueLabel(p.due, false);
    const ct = s.total ? (s.left ? `${s.left}개 남음` : '끝') : '항목 없음';
    return `<button class="cs-row${s.total && !s.left ? ' ok' : ''}" data-popen="${esc(p.id)}" title="${esc(du.t)}">
      <span class="nm">${esc(p.name)}</span><span class="ct${du.late ? ' late' : ''}">${esc(ct)}</span>
      <span class="ck-bar" aria-hidden="true"><i style="width:${s.pct}%"></i></span></button>`;
  }).join('');
  const more = list.length > 5 ? `<button class="cs-more" data-popen="">외 ${list.length - 5}개</button>` : '';
  summaryEl.innerHTML = `<p class="kicker"><button data-popen="">Project</button></p>${rows}${more}`;
}

// ─────────── 조작 ───────────
function bind() {
  if (bound) return;
  bound = true;
  // host 는 패널 본문이라 열 때마다 바뀔 수 있음. 이벤트는 위임해서 한 번만 붙임
  document.addEventListener('click', e => { if (host && host.contains(e.target)) onClick(e); });
  document.addEventListener('change', e => { if (host && host.contains(e.target)) onChange(e); });
  document.addEventListener('submit', e => { if (host && host.contains(e.target)) onSubmit(e); });
  document.addEventListener('input', e => { if (host && host.contains(e.target) && e.target.closest('.pj-addf') && e.target.name === 'text') draft = e.target.value; });
  document.addEventListener('keydown', e => { if (host && host.contains(e.target)) onKey(e); }, true);
  document.addEventListener('contextmenu', e => { if (host && host.contains(e.target)) onContext(e); });
  // 설명 접는 칸: 펼침 상태를 기억 (toggle 은 거품이 안 올라와서 capture 로 받음)
  document.addEventListener('toggle', e => { const d = e.target; if (host && host.contains(d) && d.dataset && d.dataset.dsec) d.open ? descOpen.add(d.dataset.dsec) : descOpen.delete(d.dataset.dsec); }, true);
  // 이미지 칸에 파일을 끌어다 놓기
  document.addEventListener('dragover', e => { const z = host && host.contains(e.target) && e.target.closest('[data-idrop],[data-fdrop]'); if (z && e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files')) { e.preventDefault(); z.classList.add('over'); } });
  document.addEventListener('dragleave', e => { const z = host && host.contains(e.target) && e.target.closest('[data-idrop],[data-fdrop]'); if (z && !z.contains(e.relatedTarget)) z.classList.remove('over'); });
  document.addEventListener('drop', e => { const z = host && host.contains(e.target) && e.target.closest('[data-idrop],[data-fdrop]'); if (!z) return; e.preventDefault(); z.classList.remove('over'); if (z.hasAttribute('data-fdrop')) fileUpload(e.dataTransfer.files); else upload(e.dataTransfer.files); });
}
function go(id) { pid = id || null; editItem = null; editProj = false; draft = ''; localMsg = ''; viewer = null; imgMsg = ''; fileMsg = ''; render(); if (host) host.querySelector('.ck-body').scrollTop = 0; }

function onClick(e) {
  const t = e.target;
  const open = t.closest('[data-open]'); if (open) { go(open.dataset.open); return; }
  if (t.closest('[data-vclose]') && !t.closest('figure img') && !t.closest('a')) { viewer = null; render(); return; }
  const iv = t.closest('[data-iview]'); if (iv) { view(iv.dataset.iview); return; }
  const fg = t.closest('[data-fget]'); if (fg) { fileGet(fg.dataset.fget); return; }
  const fd = t.closest('[data-fdel]');
  if (fd) {
    const p = projOf(pid), x = p && (p.files || []).find(z => z.id === fd.dataset.fdel);
    if (x && confirm(`“${x.name}” 파일을 지울까요? 드라이브 휴지통으로 옮겨집니다.`)) fileDelete(x.id);
    return;
  }
  const ir = t.closest('[data-irep]'); if (ir) { repTarget = ir.dataset.irep; const inp = host.querySelector('input[name=irep]'); if (inp) inp.click(); return; }
  const im = t.closest('[data-imove]'); if (im) { imgOp('move', im.dataset.imove, { dir: +im.dataset.dir }); return; }
  const idl = t.closest('[data-idel]');
  if (idl) {
    const p = projOf(pid), x = p && (p.images || []).find(z => z.id === idl.dataset.idel);
    if (x && confirm(`“${x.name}” 이미지를 지울까요? 드라이브 휴지통으로 옮겨집니다.`)) imgOp('delete', x.id);
    return;
  }
  if (t.closest('[data-back]')) { go(null); return; }
  if (t.closest('[data-pedit]')) { const p0 = projOf(pid); editLeads = p0 ? (p0.leads || []).slice() : []; editProj = true; render(); const f = host.querySelector('.pj-form input[name=name]'); if (f) f.focus(); return; }
  if (t.closest('[data-pcancel]')) { editProj = false; render(); return; }
  if (t.closest('[data-pdel]')) {
    const p = projOf(pid); if (!p) return;
    const n = itemsOf(p.id).length;
    if (!confirm(`“${p.name}” 프로젝트를 지울까요?${n ? ` 세부 항목 ${n}개도 함께 지워집니다.` : ''}`)) return;
    const id = p.id; editProj = false;
    run('delete', { id }, 'project').then(ok => { if (ok) go(null); });
    return;
  }
  if (t.closest('[data-complete]')) {
    const p = projOf(pid); if (!p) return;
    run('update', Object.assign({}, p, { status: 'done' }), 'project');
    return;
  }
  const f = t.closest('[data-filter]'); if (f) { ui.filter[pid] = f.dataset.filter; saveUi(); render(); return; }
  const pk = t.closest('[data-pick]');
  if (pk) {
    const m = pk.dataset.pick, cur = addPick();
    // 멤버 거르기 중이면 거르기를 풀고 고른 사람 그대로 이어감
    if (ui.filter[pid] && ui.filter[pid] !== ALL) ui.filter[pid] = ALL;
    ui.pick[pid] = cur.includes(m) ? cur.filter(x => x !== m) : cur.concat(m);
    saveUi(); render();
    const inp = host.querySelector('.pj-addf input[name=text]'); if (inp && !matchMedia('(pointer:coarse)').matches) inp.focus();
    return;
  }
  const ep = t.closest('[data-epick]');
  if (ep) {
    const m = ep.dataset.epick;
    const f2 = host.querySelector('.pj-iedit'); const txt = f2 ? f2.elements.text.value : '', lnk = f2 ? f2.elements.link.value : '';
    editPick = editPick.includes(m) ? editPick.filter(x => x !== m) : editPick.concat(m);
    render();
    const f5 = host.querySelector('.pj-iedit'); if (f5) { f5.elements.text.value = txt; f5.elements.link.value = lnk; }
    return;
  }
  const lp = t.closest('[data-lpick]');
  if (lp) {
    // 고르는 중 다시 그려도 적던 칸이 남게
    const f3 = host.querySelector('.pj-form');
    const keep = f3 ? ['name', 'due', 'status', 'desc'].reduce((o, k) => (o[k] = f3.elements[k].value, o), {}) : null;
    const m = lp.dataset.lpick;
    editLeads = editLeads.includes(m) ? editLeads.filter(x => x !== m) : editLeads.concat(m);
    render();
    const f4 = host.querySelector('.pj-form');
    if (f4 && keep) Object.keys(keep).forEach(k => { f4.elements[k].value = keep[k]; });
    return;
  }
  if (t.closest('[data-icancel]')) { editItem = null; render(); return; }
  const more = t.closest('[data-more]'); if (more) { const r = more.getBoundingClientRect(); itemMenu(more.dataset.more, r.left, r.bottom + 4); }
}

function onChange(e) {
  if (e.target.name === 'iup') { upload(e.target.files); return; }
  if (e.target.name === 'fup') { fileUpload(e.target.files); return; }
  if (e.target.name === 'irep') { const id = repTarget; repTarget = ''; if (id && e.target.files.length) upload(e.target.files, id); return; }
  const cb = e.target.closest('[data-toggle]');
  if (!cb || busy()) return;
  run('toggle', { id: cb.dataset.toggle, done: cb.checked });
}

function onSubmit(e) {
  e.preventDefault();
  const f = e.target;
  if (busy()) return;
  if (f.classList.contains('pj-newp')) {
    const name = f.elements.name.value.trim(); if (!name) return;
    f.elements.name.value = '';
    run('add', { name, status: 'active', leads: members().includes(C().me()) ? [C().me()] : [] }, 'project').then(id => { if (id && id !== true) go(id); });
    return;
  }
  if (f.classList.contains('pj-addf')) {
    let text = f.elements.text.value.trim(); if (!text) return;
    const owners = addPick();
    if (!owners.length) { localMsg = '담당을 한 명 이상 골라 주세요'; render(); return; }
    // 할 일에 주소를 같이 붙여 넣으면 링크로 떼어 냄 (예: '견적서 확인 https://docs.google.com/…')
    let link = '';
    const um = text.match(/https?:\/\/\S+/i);
    if (um) { link = um[0]; text = (text.slice(0, um.index) + text.slice(um.index + link.length)).replace(/\s{2,}/g, ' ').trim() || linkName(link); }
    localMsg = ''; draft = '';
    f.elements.text.value = '';
    run('add', { owners, text, link, project: pid, order: C().nextProjectOrder(pid) }).then(() => {
      const inp = host && host.querySelector('.pj-addf input[name=text]'); if (inp) inp.focus();
    });
    return;
  }
  if (f.classList.contains('pj-iedit')) {
    const it = D().items.find(x => x.id === f.dataset.id); if (!it) return;
    const text = f.elements.text.value.trim(); if (!text) return;
    if (!editPick.length) { localMsg = '담당을 한 명 이상 골라 주세요'; render(); return; }
    let link = f.elements.link.value.trim();
    if (link && !/^[a-z][a-z0-9+.-]*:/i.test(link)) link = 'https://' + link.replace(/^\/+/, '');
    if (link && !/^https?:\/\/\S+$/i.test(link)) { localMsg = '링크는 https://로 시작하는 주소로 넣어 주세요'; render(); return; }
    localMsg = ''; editItem = null;
    run('update', Object.assign({}, it, { text, owners: editPick.slice(), link }));
    return;
  }
  if (f.classList.contains('pj-form')) {
    const p = projOf(pid); if (!p) return;
    const name = f.elements.name.value.trim(); if (!name) return;
    editProj = false;
    run('update', Object.assign({}, p, { name, leads: editLeads.slice(), due: f.elements.due.value, status: f.elements.status.value, desc: f.elements.desc.value }), 'project');
  }
}

function onKey(e) {
  if (e.key !== 'Escape') return;
  if (viewer) { e.stopPropagation(); viewer = null; render(); return; }
  // 고치는 중이면 취소, 프로젝트 안이면 목록으로. 목록에서는 패널 닫기(shell.js)
  if (editItem) { e.stopPropagation(); editItem = null; render(); return; }
  if (editProj) { e.stopPropagation(); editProj = false; render(); return; }
  if (e.target.matches('input') && e.target.value) { e.stopPropagation(); e.target.value = ''; draft = ''; return; }
  if (pid) { e.stopPropagation(); go(null); }
}

function onContext(e) {
  if (e.target.closest('input,select,textarea')) return;
  const row = e.target.closest('.ck-row[data-id]'); if (!row) return;
  e.preventDefault(); e.stopPropagation();
  itemMenu(row.dataset.id, e.clientX, e.clientY);
}

function itemMenu(id, x, y) {
  const M = window.MYRUBI_DESK; if (!M) return;
  const it = D().items.find(z => z.id === id); if (!it) return;
  const d = done(it);
  const sib = itemsOf(it.project);
  const i = sib.indexOf(it);
  const swap = async j => {
    if (!sib[j]) return;
    const ord = sib.map((_, k) => k + 1);
    [ord[i], ord[j]] = [ord[j], ord[i]];
    for (let k = 0; k < sib.length; k++) {
      if (+sib[k].order !== ord[k]) { const ok = await run('update', Object.assign({}, sib[k], { order: ord[k] })); if (!ok) break; }
    }
  };
  M.menu(x, y, [
    { label: d ? '다시 해야 함으로' : '끝냄으로 표시', bold: true, act: () => run('toggle', { id, done: !d }) },
    ...(it.link ? [{ label: '링크 열기', act: () => window.open(it.link, '_blank', 'noopener') }] : []),
    { label: it.link ? '고치기 (내용, 담당, 링크)' : '고치기 (내용, 담당, 링크 넣기)', act: () => { editItem = id; editPick = it.owners.slice(); render(); const f = host.querySelector('.pj-iedit input[name=text]'); if (f) { f.focus(); f.select(); } } },
    '-',
    { label: '위로', disabled: i <= 0, act: () => swap(i - 1) },
    { label: '아래로', disabled: i >= sib.length - 1, act: () => swap(i + 1) },
    '-',
    { label: '지우기', act: () => { if (confirm(`“${it.text}”를 지울까요?`)) run('delete', { id }); } },
  ]);
}

/** 체크리스트가 목록을 새로 받거나 저장 상태가 바뀔 때. 고치는 중에는 요약만 */
function onData() { if (!editItem && !editProj) render(); else renderSummary(); }

// ─────────── 공개 ───────────
window.MYRUBI_PROJECT = {
  /** 로그인 뒤 호출. 데이터는 체크리스트가 불러오므로 요약 칸만 연결 */
  start(summary) {
    summaryEl = summary || summaryEl;
    if (C()) C().subscribe(onData);
    if (summaryEl && !summaryEl.dataset.bound) {
      summaryEl.dataset.bound = '1';
      summaryEl.addEventListener('click', e => {
        const o = e.target.closest('[data-popen]'); if (!o) return;
        if (typeof window.MYRUBI_PROJECT.onOpen === 'function') window.MYRUBI_PROJECT.onOpen(o.dataset.popen || null);
      });
    }
    render();
  },
  /** 패널 안에 붙이기. id 를 주면 그 프로젝트를 바로 엶 */
  mount(el, id) {
    host = el; bind();
    pid = id || null; editItem = null; editProj = false; draft = ''; localMsg = '';
    render();
    if (C()) C().reload();
  },
  unmount() { host = null; editItem = null; editProj = false; },
  /** 열려 있는 패널에서 다른 프로젝트(또는 목록)로 */
  show(id) { if (host) go(id); },
  /** 요약 칸에서 눌렀을 때 패널을 여는 함수 (shell.js 가 넣음) */
  onOpen: null,
};
})();
