// 전략상황판 지도 확대 (/strategy/*)
// 본문(Index 시트)의 지도는 <svg> 안에 <image href="/strategy/korea.svg"> 바탕 + 거래처 점으로 되어 있음.
// 본문을 innerHTML로 넣으면 스크립트가 돌지 않으므로, strategy.js가 본문을 넣은 뒤 MRMap.enhance(main)을 부름.
// 1) 바탕 그림을 인라인 SVG로 바꿔 시·도(광역시 포함)를 클릭할 수 있게 하고
// 2) 지역을 누르면 그 지역으로 확대(viewBox 애니메이션), 같은 지역이나 바다를 다시 누르거나 '전체 보기'를 누르면 원래대로.
// 확대해도 점·글자 크기는 그대로 보이도록 1/배율로 줄여 그림. 광역시 구·군 경계(.gu)와 이름(.gul)은 확대했을 때만 보임.
(function () {
  const NS = 'http://www.w3.org/2000/svg';
  const cache = {};
  const MAX_ZOOM = 8;
  const DUR = 380;

  function loadBase(href) {
    const url = href.split('?')[0] + '?v=20261214d';
    if (!cache[url]) {
      cache[url] = fetch(url, { cache: 'force-cache' })
        .then(r => { if (!r.ok) throw new Error(r.status); return r.text(); })
        .then(t => new DOMParser().parseFromString(t, 'image/svg+xml').documentElement);
    }
    return cache[url];
  }

  const num = (el, a) => parseFloat(el.getAttribute(a));
  const ease = t => (t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

  function anchorOf(el) {
    let p = el.previousElementSibling;
    while (p && !/^(circle|rect)$/.test(p.tagName)) p = p.previousElementSibling;
    if (!p) return null;
    if (p.tagName === 'circle') return [num(p, 'cx'), num(p, 'cy')];
    return [num(p, 'x') + num(p, 'width') / 2, num(p, 'y') + num(p, 'height') / 2];
  }

  function setup(img, base) {
    const svg = img.ownerSVGElement;
    if (!svg || svg.dataset.zoom) return;
    svg.dataset.zoom = '1';
    const vb = svg.viewBox.baseVal;
    const W = vb.width, H = vb.height;

    const g = document.createElementNS(NS, 'g');
    g.setAttribute('class', 'mapbase');
    Array.from(base.children).forEach(c => g.appendChild(document.importNode(c, true)));
    img.replaceWith(g);
    const lb = g.querySelector('.lb');
    const lbSize = lb ? num(lb, 'font-size') || 11 : 11;
    const gul = g.querySelector('.gul');
    const gulSize = gul ? num(gul, 'font-size') || 8.5 : 8.5;
    const GU_AT = 2; // 이 배율 이상 확대하면 광역시 구·군 경계와 이름을 보여줌

    // 이름 글자가 없는 검정 점(오프라인 샵)은 확대했을 때만 이름을 보여줌 (<title>의 ' · ' 앞부분)
    const LABEL_AT = 2.5;
    Array.from(svg.querySelectorAll('circle[fill="#101114"]')).forEach(c => {
      const n = c.nextElementSibling;
      if (n && n.tagName === 'text') return;
      const t = c.querySelector('title');
      if (!t) return;
      const tx = document.createElementNS(NS, 'text');
      tx.setAttribute('x', num(c, 'cx') + 7); tx.setAttribute('y', num(c, 'cy') + 3.5);
      tx.setAttribute('font-size', '10.5'); tx.setAttribute('fill', '#6e6f73');
      tx.setAttribute('class', 'zl'); tx.setAttribute('stroke', '#f4f4f4'); tx.setAttribute('stroke-width', '2.5');
      tx.textContent = t.textContent.split(' · ')[0];
      c.after(tx);
    });

    // 바탕 뒤에 오는 요소 = 거래처 표시. 원래 값을 기억해 두고 배율에 맞춰 줄임
    const marks = [];
    for (let el = g.nextElementSibling; el; el = el.nextElementSibling) {
      const o = { el, sw: num(el, 'stroke-width') };
      if (el.tagName === 'circle') o.r = num(el, 'r');
      else if (el.tagName === 'rect') { o.w = num(el, 'width'); o.h = num(el, 'height'); o.cx = num(el, 'x') + o.w / 2; o.cy = num(el, 'y') + o.h / 2; }
      else if (el.tagName === 'text') {
        o.a = anchorOf(el); o.x = num(el, 'x'); o.y = num(el, 'y'); o.fs = num(el, 'font-size');
        o.ts = Array.from(el.querySelectorAll('tspan')).map(t => ({ t, fs: num(t, 'font-size'), dy: num(t, 'dy') }));
      }
      marks.push(o);
    }

    function scaleMarks(z) {
      marks.forEach(o => {
        const el = o.el;
        if (!isNaN(o.sw)) el.setAttribute('stroke-width', o.sw / z);
        if (o.r !== undefined) el.setAttribute('r', o.r / z);
        else if (o.w !== undefined) {
          el.setAttribute('width', o.w / z); el.setAttribute('height', o.h / z);
          el.setAttribute('x', o.cx - o.w / z / 2); el.setAttribute('y', o.cy - o.h / z / 2);
        } else if (o.fs) {
          const ax = o.a ? o.a[0] : o.x, ay = o.a ? o.a[1] : o.y;
          const x = ax + (o.x - ax) / z, y = ay + (o.y - ay) / z;
          el.setAttribute('x', x); el.setAttribute('y', y); el.setAttribute('font-size', o.fs / z);
          o.ts.forEach(s => {
            s.t.setAttribute('x', x);
            if (s.fs) s.t.setAttribute('font-size', s.fs / z);
            if (!isNaN(s.dy)) s.t.setAttribute('dy', s.dy / z);
          });
        }
      });
      if (lb) lb.setAttribute('font-size', lbSize / z);
      svg.classList.toggle('zl-on', z >= LABEL_AT);
      if (gul) gul.setAttribute('font-size', gulSize / z);
      svg.classList.toggle('gu-on', z >= GU_AT);
    }

    // 전체 보기 버튼과 지역 이름
    const box = svg.parentElement;
    box.classList.add('zoomable');
    const bar = document.createElement('div');
    bar.className = 'mapbar';
    bar.innerHTML = '<span class="nm"></span><button type="button">전체 보기</button>';
    box.insertBefore(bar, svg);
    const nm = bar.querySelector('.nm');

    let cur = [0, 0, W, H], active = null, raf = 0;
    function animateTo(t) {
      cancelAnimationFrame(raf);
      const from = cur.slice(), t0 = performance.now();
      const step = now => {
        const k = Math.min(1, (now - t0) / DUR), e = ease(k);
        cur = from.map((v, i) => v + (t[i] - v) * e);
        svg.setAttribute('viewBox', cur.map(v => v.toFixed(2)).join(' '));
        scaleMarks(W / cur[2]);
        if (k < 1) raf = requestAnimationFrame(step);
      };
      raf = requestAnimationFrame(step);
    }
    function reset() {
      if (active) active.classList.remove('on');
      active = null; box.classList.remove('zoomed'); nm.textContent = '';
      animateTo([0, 0, W, H]);
    }
    function zoomTo(p) {
      if (active === p) return reset();
      if (active) active.classList.remove('on');
      active = p; p.classList.add('on');
      const b = p.getBBox();
      const pad = Math.max(b.width, b.height) * .12 + 4;
      let w = Math.max(b.width + pad * 2, W / MAX_ZOOM), h = b.height + pad * 2;
      if (w / h > W / H) h = w * H / W; else w = h * W / H;
      const x = b.x + b.width / 2 - w / 2, y = b.y + b.height / 2 - h / 2;
      box.classList.add('zoomed'); nm.textContent = p.dataset.n || '';
      animateTo([x, y, w, h]);
    }
    function regionAt(e) {
      if (e.target.closest && e.target.closest('.rg')) return e.target;
      const els = document.elementsFromPoint ? document.elementsFromPoint(e.clientX, e.clientY) : [];
      return els.find(x => x.parentNode && x.parentNode.classList && x.parentNode.classList.contains('rg')) || null;
    }
    svg.addEventListener('click', e => {
      const p = regionAt(e);
      if (p) zoomTo(p); else if (active) reset();
    });
    bar.querySelector('button').addEventListener('click', reset);
    svg.addEventListener('keydown', e => { if (e.key === 'Escape') reset(); });
  }

  async function enhance(root) {
    const imgs = Array.from((root || document).querySelectorAll('svg image[href*="korea.svg"]'));
    if (!imgs.length) return;
    let base;
    try { base = await loadBase(imgs[0].getAttribute('href')); } catch (e) { return; }
    if (!base || !base.querySelector('.rg')) return;
    imgs.forEach(img => setup(img, base));
  }

  window.MRMap = { enhance };
})();
