/* Section 7: animated flow diagram of one salary -> taxes -> public spending. Data: D.flow (see report.py).
   Inlined into docs/index.html by report.py. Wide screens get an SVG Sankey, narrow screens get stacked bars.
   A spending area's breakdown opens beside the Sankey (wide), below it (medium) or under its own row (narrow). */
(function () {
  const F = D.flow, root = document.getElementById('flow');
  const $ = q => root.querySelector(q);
  const eur = n => '€' + Math.round(n).toLocaleString('en-IE');
  const TAX = [
    { name: () => 'Income tax', c: '#2a6fdb' },
    { name: y => (y < 2011 ? 'Health & income levies' : 'USC'), c: '#e07b00' },
    { name: () => 'PRSI', c: '#8c5bd1' },
    { name: () => 'VAT (estimate)', c: '#c0397f' },
  ];
  const KEEP = '#1b9e77', NET = '#2f9fb3';
  const SHORT = { 'Recreation, culture and religion': 'Culture & sport', 'Housing and community amenities': 'Housing', 'Environmental protection': 'Environment',
    'General public services': 'Running the State & debt', 'Public order and safety': 'Gardaí, courts, prisons', 'Economic affairs': 'Economy & transport' };
  const FCOL = ['#d1493f', '#e8833a', '#d9a400', '#7a9e2f', '#2aa9c8', '#4a7c59', '#b0688f', '#6b7fd7', '#9a7b4f', '#7d8597'];
  const fname = f => SHORT[f] || f;

  let hot = null; // key of the part being hovered or tapped; its bar, bands and label are highlighted
  function mark() { root.querySelectorAll('.fl-draw [data-k]').forEach(e => e.classList.toggle('on', e.dataset.k === hot)); }
  let open = null; // index of the spending area whose breakdown is showing
  let salary = 100000, year = F.years[F.years.length - 1], shown = null, raf = 0, timer = 0;
  const state = () => F.salaries[salary][year].concat(F.shares[year]); // [4 taxes, keep, ...function shares %]

  root.innerHTML = `
    <div class="fl-controls">
      <div class="fl-chips" role="group" aria-label="Salary">${Object.keys(F.salaries).map(s => `<button type="button" data-s="${s}">€${s / 1000}k</button>`).join('')}</div>
      <div class="fl-time">
        <button type="button" class="fl-play" aria-label="Play through the years">▶ Play</button>
        <input type="range" min="${F.years[0]}" max="${F.years[F.years.length - 1]}" value="${year}" aria-label="Year">
        <output></output>
      </div>
    </div>
    <div class="fl-head"></div>
    <div class="fl-body"><div class="fl-draw"></div><div class="fl-side"></div></div>
    <div class="fl-info" aria-live="polite"></div>
    <div class="fl-cats"><span>Click a spending area to see what’s inside it:</span>${F.functions.map((f, i) => `<button type="button" data-f="${i}" aria-expanded="false">${fname(f).replace('&', '&amp;')}</button>`).join('')}</div>
    <div class="fl-below"><div class="fl-sub" hidden>
      <div class="fl-sub-head"><h4></h4><button type="button" class="fl-play" aria-label="Play through the years">▶ Play</button><span class="fl-sub-year"></span><button type="button" class="fl-close" aria-label="Close breakdown">✕</button></div>
      <p class="fl-sub-total"></p>
      <div class="fl-sub-rows"></div>
      <p class="note"></p>
    </div></div>`;

  const panel = $('.fl-sub');
  const narrow = () => root.parentElement.clientWidth < 660;
  // choose the layout and move the (single) breakdown panel to where that layout wants it
  function place() {
    const side = open !== null && !narrow() && document.documentElement.clientWidth >= 1000;
    root.classList.toggle('side', side);
    root.classList.toggle('narrow', narrow());
    let to = side ? $('.fl-side') : $('.fl-below');
    if (narrow() && open !== null) to = $(`.fl-slot[data-slot="${open}"]`) || to;
    if (panel.parentNode !== to) to.appendChild(panel);
    root.querySelectorAll('.fl-draw .fl-fn').forEach(r => r.setAttribute('aria-expanded', String(r.dataset.k === `f${open}`)));
  }
  // update text and attributes in place, so rows (and the panel sitting between them) survive each animation frame
  function morph(a, b) {
    if (a.nodeType === 3) { if (a.data !== b.data) a.data = b.data; return; }
    for (const at of b.attributes) if (at.name !== 'class' && at.name !== 'aria-expanded' && a.getAttribute(at.name) !== at.value) a.setAttribute(at.name, at.value);
    if (a.classList.contains('fl-slot')) return;
    if (a.childNodes.length !== b.childNodes.length) { a.innerHTML = b.innerHTML; return; }
    [...a.childNodes].forEach((n, i) => morph(n, b.childNodes[i]));
  }
  function breakdown(v) {
    if (open === null) return;
    const B = F.breakdowns[open], a = B.shares[Math.floor(year)], tot = (v[0] + v[1] + v[2] + v[3]) * v[5 + open] / v.slice(5).reduce((x, y) => x + y, 0);
    const top = Math.max(...a, 1);
    panel.querySelector('.fl-sub-year').textContent = year;
    panel.querySelector('.fl-sub-total').innerHTML = `<b>${eur(tot)}</b> of the tax on a ${eur(salary)} salary (${eur(tot / 12)} a month), split the way the State split this spending:`;
    panel.querySelectorAll('.fl-sub-rows .fl-fn').forEach((row, j) => {
      const amt = tot * a[j] / 100;
      row.querySelector('b').textContent = (amt <= -0.5 ? '−' : '') + eur(Math.abs(amt));
      row.querySelector('small').textContent = Math.round(a[j]) === 0 && a[j] !== 0 ? (a[j] > 0 ? '<1%' : '0%') : Math.round(a[j]) + '%';
      row.querySelector('i').style.width = Math.max(0, a[j]) / top * 100 + '%';
    });
    const notes = [];
    if (F.shares_year[year] !== year) notes.push(`Spending figures for ${year} are not out yet, so this uses the ${F.shares_year[year]} split.`);
    if (year === 2010 && F.functions[open] === 'Economic affairs') notes.push('Most of “Business, jobs and general economic support” in 2010 is the bank bailout.');
    notes.push('Source: Eurostat, government expenditure by function (COFOG). A proportional share: tax is not earmarked.');
    panel.querySelector('.note').textContent = notes.join(' ');
  }
  function show(i) {
    open = i === open ? null : i;
    root.querySelectorAll('.fl-cats button').forEach(b => b.setAttribute('aria-expanded', String(+b.dataset.f === open)));
    panel.hidden = open === null;
    place();
    draw(shown || state());
    if (open === null) return;
    panel.querySelector('h4').textContent = `What’s inside ${F.functions[open].toLowerCase()}`;
    panel.querySelector('.fl-sub-rows').innerHTML = F.breakdowns[open].names.map(n => `<div class="fl-fn"><div class="fl-row"><span>${n}</span><b></b><small></small></div><div class="fl-track"><i style="background:${FCOL[open]}"></i></div></div>`).join('');
    breakdown(shown || state());
    place();
    panel.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }

  function ribbon(x0, t0, b0, x1, t1, b1) {
    const m = (x0 + x1) / 2;
    return `M${x0},${t0}C${m},${t0} ${m},${t1} ${x1},${t1}L${x1},${b1}C${m},${b1} ${m},${b0} ${x0},${b0}Z`;
  }
  // push label positions apart so small slices stay readable
  function spread(ys, gap, min, max) {
    const out = ys.slice();
    for (let i = 0; i < out.length; i++) out[i] = Math.max(out[i], i ? out[i - 1] + gap : min);
    for (let i = out.length - 1; i >= 0; i--) out[i] = Math.min(out[i], i < out.length - 1 ? out[i + 1] - gap : max);
    return out;
  }

  function sankey(v) {
    const W = Math.round(Math.max(780, Math.min(1000, $('.fl-draw').clientWidth)));
    const H = 580, P = 10, X0 = 128, X3 = W - 222, NW = 14, G = 26, span = X3 - X0, tight = W < 940;
    const X1 = X0 + span * .311, XV = X0 + span * .483, X2 = X0 + span * .711;
    const s = (H - 2 * P - 3 * G - 46) / salary, taxes = v.slice(0, 4), keep = v[4], vat = taxes[3], net = keep + vat;
    const tot = taxes.reduce((a, b) => a + b, 0), potH = tot * s, keepH = keep * s, netH = net * s, vatH = vat * s;
    let out = '', y = P, src = P + (H - 2 * P - salary * s) / 2, pot = P;
    const srcTop = src, mids = [], lab = [];
    // step 1: income tax, USC and PRSI come off the salary
    taxes.slice(0, 3).forEach((t, i) => {
      const h = t * s, k = `t${i}`;
      out += `<path class="fl-link" data-k="${k}" fill="${TAX[i].c}" d="${ribbon(X0 + NW, src, src + h, X1, y, y + h)}"/>`;
      out += `<path class="fl-link" data-k="${k}" fill="${TAX[i].c}" d="${ribbon(X1 + NW, y, y + h, X2, pot, pot + h)}"/>`;
      out += `<rect data-k="${k}" x="${X1}" y="${y}" width="${NW}" height="${Math.max(h, 1.5)}" rx="3" fill="${TAX[i].c}"/>`;
      mids.push(y + h / 2);
      lab.push([TAX[i].name(year), eur(t)]);
      src += h; pot += h; y += h + G;
    });
    const netTop = Math.max(y + 10, H - P - netH);
    out += `<path class="fl-link" data-k="net" fill="${NET}" d="${ribbon(X0 + NW, src, src + netH, X1, netTop, netTop + netH)}"/>`;
    out += `<rect data-k="net" x="${X1}" y="${netTop}" width="${NW}" height="${netH}" rx="3" fill="${NET}"/>`;
    // step 2: VAT is paid out of take-home pay, as it is spent
    const vy = netTop - 14, keepTop = H - P - keepH;
    out += `<path class="fl-link" data-k="t3" fill="${TAX[3].c}" d="${ribbon(X1 + NW, netTop, netTop + vatH, XV, vy, vy + vatH)}"/>`;
    out += `<path class="fl-link" data-k="t3" fill="${TAX[3].c}" d="${ribbon(XV + NW, vy, vy + vatH, X2, pot, pot + vatH)}"/>`;
    out += `<rect data-k="t3" x="${XV}" y="${vy}" width="${NW}" height="${Math.max(vatH, 1.5)}" rx="3" fill="${TAX[3].c}"/>`;
    out += `<path class="fl-link" data-k="keep" fill="${KEEP}" d="${ribbon(X1 + NW, netTop + vatH, netTop + netH, X2, keepTop, keepTop + keepH)}"/>`;
    out += `<rect data-k="keep" x="${X2}" y="${keepTop}" width="${NW}" height="${keepH}" rx="3" fill="${KEEP}"/>`;
    out += `<rect x="${X0}" y="${srcTop}" width="${NW}" height="${salary * s}" rx="3" fill="#7d8597"/>`;
    out += `<rect x="${X2}" y="${P}" width="${NW}" height="${potH}" rx="3" fill="#7d8597"/>`;
    const ly = spread(mids.map(m => m - (tight ? 12 : 4)), tight ? 36 : 19, P + 12, H);
    lab.forEach(([n, a], i) => {
      const x = X1 + NW + 8, nm_ = n.replace('&', '&amp;');
      out += tight ? `<text data-k="t${i}" class="fl-t fl-s" x="${x}" y="${ly[i] + 4}">${nm_}</text><text data-k="t${i}" class="fl-t fl-s" x="${x}" y="${ly[i] + 19}">${a}</text>`
                   : `<text data-k="t${i}" class="fl-t" x="${x}" y="${ly[i] + 4}">${nm_}  ${a}</text>`;
    });
    const vm = vy + Math.max(vatH, 16) / 2;
    out += `<text data-k="t3" class="fl-t" x="${XV + NW + 7}" y="${vm - 3}">VAT as you spend</text><text data-k="t3" class="fl-t" x="${XV + NW + 7}" y="${vm + 14}">${eur(vat)} (est.)</text>`;
    const midS = srcTop + salary * s / 2;
    out += `<text class="fl-t fl-b" text-anchor="end" x="${X0 - 10}" y="${midS - 6}">Salary</text><text class="fl-t fl-big" text-anchor="end" x="${X0 - 10}" y="${midS + 18}">${eur(salary)}</text>`;
    const nm = netTop + netH / 2;
    out += `<g data-k="net" text-anchor="end"><text class="fl-t fl-lab" x="${X1 - 12}" y="${nm - 24}">Take-home pay</text><text class="fl-t fl-big" x="${X1 - 12}" y="${nm + 4}">${eur(net)}</text><text class="fl-t fl-s" x="${X1 - 12}" y="${nm + 26}">${eur(net / 12)} a month</text><text class="fl-t fl-s" x="${X1 - 12}" y="${nm + 43}">what hits your bank</text></g>`;
    const km = keepTop + keepH / 2;
    out += `<text data-k="keep" class="fl-t fl-b" x="${X2 + NW + 14}" y="${km - 16}">Left after VAT</text><text data-k="keep" class="fl-t fl-huge" fill="${KEEP}" x="${X2 + NW + 14}" y="${km + 20}">${eur(keep)}</text><text data-k="keep" class="fl-t fl-m" x="${X2 + NW + 14}" y="${km + 44}">${eur(keep / 12)} a month</text>`;
    // fan out to spending areas
    const sh = v.slice(5), sum = sh.reduce((a, b) => a + b, 0), n = sh.length;
    const FH = Math.max(potH, 262), fg = (FH - potH) / (n - 1);
    let a = P, b = P; const fm = [];
    sh.forEach((p, i) => {
      const h = potH * p / sum, k = `f${i}`;
      out += `<path class="fl-link" data-k="${k}" fill="${FCOL[i]}" d="${ribbon(X2 + NW, a, a + h, X3, b, b + h)}"/>`;
      out += `<rect data-k="${k}" x="${X3}" y="${b}" width="${NW - 4}" height="${Math.max(h, 1.5)}" rx="2" fill="${FCOL[i]}"/><rect data-k="${k}" x="${X3 - 4}" y="${b + h / 2 - Math.max(h, 12) / 2}" width="${NW + 4}" height="${Math.max(h, 12)}" fill="transparent"/>`;
      fm.push(b + h / 2); a += h; b += h + fg;
    });
    const fy = spread(fm, 25, P + 8, Math.max(FH, 262) + 14);
    sh.forEach((p, i) => {
      out += `<text data-k="f${i}" class="fl-t fl-s" x="${X3 + NW + 4}" y="${fy[i] + 1}">${fname(F.functions[i]).replace('&', '&amp;')}</text><text data-k="f${i}" class="fl-t fl-s fl-v" x="${X3 + NW + 4}" y="${fy[i] + 13}">${eur(tot * p / sum)}</text>`;
    });
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Flow of a ${eur(salary)} salary into payroll taxes and take-home pay, then VAT on spending, and public spending in ${year}">${out}</svg>`;
  }

  function bars(v) {
    const taxes = v.slice(0, 4), keep = v[4], net = keep + taxes[3], tot = taxes.reduce((a, b) => a + b, 0), sh = v.slice(5), sum = sh.reduce((a, b) => a + b, 0);
    const parts = taxes.map((t, i) => ({ k: `t${i}`, n: TAX[i].name(year), v: t, c: TAX[i].c })).concat([{ k: 'keep', n: 'Left after VAT', v: keep, c: KEEP }]);
    const row = p => `<div class="fl-row" data-k="${p.k}"><span class="fl-dot" style="background:${p.c}"></span><span>${p.n}</span><b>${eur(p.v)}</b></div>`;
    const stack = (ps, of) => `<div class="fl-stack">${ps.map(p => `<i data-k="${p.k}" style="width:${p.v / of * 100}%;background:${p.c}"></i>`).join('')}</div>`;
    const home = { k: 'net', n: '<strong>Take-home pay</strong>', v: net, c: NET };
    const top = Math.max(...sh);
    return `<h4>1. From your ${eur(salary)} salary</h4>
      ${stack(parts.slice(0, 3).concat([home]), salary)}
      ${parts.slice(0, 3).concat([home]).map(row).join('')}
      <h4>2. When you spend your ${eur(net)} take-home pay</h4>
      ${stack(parts.slice(3), net)}
      ${parts.slice(3).map(row).join('')}
      <h4>3. Your ${eur(tot)} of tax, including VAT, goes on</h4>
      ${sh.map((p, i) => `<div class="fl-fn" data-k="f${i}" role="button" tabindex="0"><div class="fl-row"><span>${fname(F.functions[i])}</span><b>${eur(tot * p / sum)}</b><em aria-hidden="true"></em></div><div class="fl-track"><i style="width:${p / top * 100}%;background:${FCOL[i]}"></i></div></div><div class="fl-slot" data-slot="${i}"></div>`).join('')}`;
  }

  function draw(v) {
    shown = v;
    const box = $('.fl-draw');
    if (narrow()) {
      const t = document.createElement('div'); t.innerHTML = `<div class="fl-bars">${bars(v)}</div>`;
      const cur = box.querySelector('.fl-bars');
      if (cur) morph(cur, t.firstChild); else box.innerHTML = t.innerHTML;
    } else {
      if (box.contains(panel)) $('.fl-below').appendChild(panel);
      box.innerHTML = sankey(v);
    }
    place();
    mark();
    const tot = v[0] + v[1] + v[2] + v[3];
    $('.fl-head').innerHTML = `In <b>${year}</b>, about <b>${Math.round((tot - v[3]) / salary * 100)}%</b> of this salary came off in payroll taxes. Add the VAT paid when the rest is spent and about <b>${Math.round(tot / salary * 100)}%</b> went in tax.`;
    $('output').textContent = year;
    breakdown(v);
  }

  function info(k) {
    const el = $('.fl-info'), v = state();
    const tot = v[0] + v[1] + v[2] + v[3], sh = v.slice(5);
    if (!k) { el.textContent = year === 2010 ? '2010 is unusual: the bank bailout was counted as government spending that year, which is why “Economy & transport” is so large.' : 'Hover or tap any part to see what it is.'; return; }
    let t;
    if (k === 'net') t = `Take-home pay: ${eur(v[3] + v[4])} a year (${eur((v[3] + v[4]) / 12)} a month). This is what hits your bank account, after income tax, ${TAX[1].name(year)} and PRSI.`;
    else if (k === 'keep') t = `Left after VAT: ${eur(v[4])} a year (${eur(v[4] / 12)} a month). Your take-home pay, less the estimated VAT you pay if you spend all of it.`;
    else if (k[0] === 't') { const i = +k.slice(1); t = `${TAX[i].name(year)}: ${eur(v[i])} a year, ${eur(v[i] / 12)} a month, ${(v[i] / salary * 100).toFixed(1)}% of salary.`; }
    else { const i = +k.slice(1); t = `${F.functions[i]}: ${sh[i].toFixed(1)}% of government spending in ${F.shares_year[year]}, so about ${eur(tot * sh[i] / 100)} of this person's tax.`; }
    el.textContent = t;
  }

  function go(animate) {
    cancelAnimationFrame(raf);
    const to = state(), from = shown, still = !animate || !from || matchMedia('(prefers-reduced-motion: reduce)').matches;
    root.querySelectorAll('.fl-chips button').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.s === salary)));
    info(null);
    if (still) { draw(to); return; }
    const t0 = performance.now();
    const step = now => {
      const p = Math.min(1, (now - t0) / 550), e = p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
      draw(from.map((x, i) => x + (to[i] - x) * e));
      if (p < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    setTimeout(() => { if (shown !== to && state().every((x, i) => x === to[i])) { cancelAnimationFrame(raf); draw(to); } }, 900);
  }

  const playLabel = t => root.querySelectorAll('.fl-play').forEach(b => { b.textContent = t; });
  function stop() { clearInterval(timer); timer = 0; playLabel('▶ Play'); }
  const range = $('input[type=range]');
  range.addEventListener('input', () => { stop(); year = +range.value; go(true); });
  root.querySelectorAll('.fl-play').forEach(btn => btn.addEventListener('click', () => {
    if (timer) { stop(); return; }
    if (year === F.years[F.years.length - 1]) { year = F.years[0]; range.value = year; go(true); }
    playLabel('❚❚ Pause');
    timer = setInterval(() => {
      if (year >= F.years[F.years.length - 1]) { stop(); return; }
      year += 1; range.value = year; go(true);
    }, 950);
  }));
  root.querySelectorAll('.fl-cats button').forEach(b => b.addEventListener('click', () => show(+b.dataset.f)));
  $('.fl-close').addEventListener('click', () => show(open));
  // pointerup rather than click: while playing, the diagram is redrawn between press and release
  let down = null;
  $('.fl-draw').addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; });
  $('.fl-draw').addEventListener('pointerup', e => {
    const t = e.target.closest('[data-k^=f]');
    if (t && down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 8) show(+t.dataset.k.slice(1));
    down = null;
  });
  root.querySelectorAll('.fl-chips button').forEach(b => b.addEventListener('click', () => { salary = +b.dataset.s; go(true); }));
  const pick = e => { const t = e.target.closest('[data-k]'); hot = t ? t.dataset.k : null; mark(); info(hot); };
  $('.fl-draw').addEventListener('pointerover', pick);
  $('.fl-draw').addEventListener('click', pick);
  $('.fl-draw').addEventListener('pointerleave', e => { if (e.pointerType === 'touch') return; hot = null; mark(); info(null); });
  $('.fl-draw').addEventListener('keydown', e => {
    const t = e.target.closest('.fl-fn');
    if (t && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); show(+t.dataset.k.slice(1)); }
  });
  let lastW = null;
  const onSize = () => { const w = $('.fl-draw').clientWidth; if (w !== lastW) { lastW = w; draw(shown || state()); } };
  new ResizeObserver(() => requestAnimationFrame(onSize)).observe($('.fl-draw'));
  addEventListener('resize', onSize);
  go(false);
})();
