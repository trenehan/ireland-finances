/* Section 7: animated flow diagram of one salary -> taxes -> public spending. Data: D.flow (see report.py).
   Inlined into docs/index.html by report.py. Wide screens get an SVG Sankey, narrow screens get stacked bars. */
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
  const KEEP = '#1b9e77';
  const SHORT = { 'Recreation, culture and religion': 'Culture & sport', 'Housing and community amenities': 'Housing', 'Environmental protection': 'Environment',
    'General public services': 'Running the State & debt', 'Public order and safety': 'Gardaí, courts, prisons', 'Economic affairs': 'Economy & transport' };
  const FCOL = ['#d1493f', '#e8833a', '#d9a400', '#7a9e2f', '#2aa9c8', '#4a7c59', '#b0688f', '#6b7fd7', '#9a7b4f', '#7d8597'];
  const fname = f => SHORT[f] || f;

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
    <div class="fl-draw"></div>
    <div class="fl-info" aria-live="polite"></div>
    <div class="fl-cats"><span>Click a spending area to see what’s inside it:</span>${F.functions.map((f, i) => `<button type="button" data-f="${i}" aria-expanded="false">${fname(f).replace('&', '&amp;')}</button>`).join('')}</div>
    <div class="fl-sub" hidden>
      <div class="fl-sub-head"><h4></h4><button type="button" class="fl-play" aria-label="Play through the years">▶ Play</button><span class="fl-sub-year"></span><button type="button" class="fl-close" aria-label="Close breakdown">✕</button></div>
      <p class="fl-sub-total"></p>
      <div class="fl-sub-rows"></div>
      <p class="note"></p>
    </div>`;

  const panel = $('.fl-sub');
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
    if (open === null) return;
    panel.querySelector('h4').textContent = `What’s inside ${F.functions[open].toLowerCase()}`;
    panel.querySelector('.fl-sub-rows').innerHTML = F.breakdowns[open].names.map(n => `<div class="fl-fn"><div class="fl-row"><span>${n}</span><b></b><small></small></div><div class="fl-track"><i style="background:${FCOL[open]}"></i></div></div>`).join('');
    breakdown(shown || state());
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
    const W = 1000, H = 580, P = 10, X0 = 128, X1 = 382, X2 = 590, X3 = 778, NW = 14, G = 26;
    const s = (H - 2 * P - 3 * G - 46) / salary, taxes = v.slice(0, 4), keep = v[4];
    const tot = taxes.reduce((a, b) => a + b, 0), potH = tot * s, keepH = keep * s;
    let out = '', y = P, src = P + (H - 2 * P - salary * s) / 2, pot = P;
    const srcTop = src, mids = [], lab = [];
    taxes.forEach((t, i) => {
      const h = t * s, k = `t${i}`;
      out += `<path class="fl-link" data-k="${k}" fill="${TAX[i].c}" d="${ribbon(X0 + NW, src, src + h, X1, y, y + h)}"/>`;
      out += `<path class="fl-link" data-k="${k}" fill="${TAX[i].c}" d="${ribbon(X1 + NW, y, y + h, X2, pot, pot + h)}"/>`;
      out += `<rect data-k="${k}" x="${X1}" y="${y}" width="${NW}" height="${Math.max(h, 1.5)}" rx="3" fill="${TAX[i].c}"/>`;
      mids.push(y + h / 2);
      lab.push(`${TAX[i].name(year)}  ${eur(t)}`);
      src += h; pot += h; y += h + G;
    });
    const keepTop = Math.max(y + 10, H - P - keepH);
    out += `<path class="fl-link" data-k="keep" fill="${KEEP}" d="${ribbon(X0 + NW, src, src + keepH, X2, keepTop, keepTop + keepH)}"/>`;
    out += `<rect data-k="keep" x="${X2}" y="${keepTop}" width="${NW}" height="${keepH}" rx="3" fill="${KEEP}"/>`;
    out += `<rect x="${X0}" y="${srcTop}" width="${NW}" height="${salary * s}" rx="3" fill="#7d8597"/>`;
    out += `<rect x="${X2}" y="${P}" width="${NW}" height="${potH}" rx="3" fill="#7d8597"/>`;
    const ly = spread(mids.map(m => m - 4), 19, P + 12, H);
    lab.forEach((t, i) => { out += `<text data-k="t${i}" class="fl-t" x="${X1 + NW + 8}" y="${ly[i] + 4}">${t.replace('&', '&amp;')}</text>`; });
    const midS = srcTop + salary * s / 2;
    out += `<text class="fl-t fl-b" text-anchor="end" x="${X0 - 10}" y="${midS - 6}">Salary</text><text class="fl-t fl-big" text-anchor="end" x="${X0 - 10}" y="${midS + 18}">${eur(salary)}</text>`;
    const km = keepTop + keepH / 2;
    out += `<text class="fl-t fl-b" x="${X2 + NW + 14}" y="${km - 16}">You keep</text><text class="fl-t fl-huge" fill="${KEEP}" x="${X2 + NW + 14}" y="${km + 20}">${eur(keep)}</text><text class="fl-t fl-m" x="${X2 + NW + 14}" y="${km + 44}">${eur(keep / 12)} a month</text>`;
    // fan out to spending areas
    const sh = v.slice(5), sum = sh.reduce((a, b) => a + b, 0), n = sh.length;
    const FH = Math.max(potH, 262), fg = (FH - potH) / (n - 1);
    let a = P, b = P; const fm = [];
    sh.forEach((p, i) => {
      const h = potH * p / sum, k = `f${i}`;
      out += `<path class="fl-link" data-k="${k}" fill="${FCOL[i]}" d="${ribbon(X2 + NW, a, a + h, X3, b, b + h)}"/>`;
      out += `<rect data-k="${k}" x="${X3}" y="${b}" width="${NW - 4}" height="${Math.max(h, 1.5)}" rx="2" fill="${FCOL[i]}"/>`;
      fm.push(b + h / 2); a += h; b += h + fg;
    });
    const fy = spread(fm, 25, P + 8, Math.max(FH, 262) + 14);
    sh.forEach((p, i) => {
      out += `<text data-k="f${i}" class="fl-t fl-s" x="${X3 + NW + 4}" y="${fy[i] + 1}">${fname(F.functions[i]).replace('&', '&amp;')}</text><text data-k="f${i}" class="fl-t fl-s fl-v" x="${X3 + NW + 4}" y="${fy[i] + 13}">${eur(tot * p / sum)}</text>`;
    });
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Flow of a ${eur(salary)} salary into taxes, take-home pay and public spending in ${year}">${out}</svg>`;
  }

  function bars(v) {
    const taxes = v.slice(0, 4), keep = v[4], tot = taxes.reduce((a, b) => a + b, 0), sh = v.slice(5), sum = sh.reduce((a, b) => a + b, 0);
    const parts = taxes.map((t, i) => ({ k: `t${i}`, n: TAX[i].name(year), v: t, c: TAX[i].c })).concat([{ k: 'keep', n: 'You keep', v: keep, c: KEEP }]);
    const top = Math.max(...sh);
    return `<h4>Your ${eur(salary)} splits into</h4>
      <div class="fl-stack">${parts.map(p => `<i data-k="${p.k}" style="width:${p.v / salary * 100}%;background:${p.c}"></i>`).join('')}</div>
      ${parts.map(p => `<div class="fl-row" data-k="${p.k}"><span class="fl-dot" style="background:${p.c}"></span><span>${p.n}</span><b>${eur(p.v)}</b></div>`).join('')}
      <h4>And your ${eur(tot)} of tax goes on</h4>
      ${sh.map((p, i) => `<div class="fl-fn" data-k="f${i}"><div class="fl-row"><span>${fname(F.functions[i])}</span><b>${eur(tot * p / sum)}</b></div><div class="fl-track"><i style="width:${p / top * 100}%;background:${FCOL[i]}"></i></div></div>`).join('')}`;
  }

  function draw(v) {
    shown = v;
    const box = $('.fl-draw');
    box.innerHTML = box.clientWidth < 620 ? bars(v) : sankey(v);
    const tot = v[0] + v[1] + v[2] + v[3];
    $('.fl-head').innerHTML = `In <b>${year}</b>, about <b>${Math.round(tot / salary * 100)}%</b> of this salary went in tax, including VAT on what was spent.`;
    $('output').textContent = year;
    breakdown(v);
  }

  function info(k) {
    const el = $('.fl-info'), v = state();
    const tot = v[0] + v[1] + v[2] + v[3], sh = v.slice(5);
    if (!k) { el.textContent = year === 2010 ? '2010 is unusual: the bank bailout was counted as government spending that year, which is why “Economy & transport” is so large.' : 'Hover or tap any part to see what it is.'; return; }
    let t;
    if (k === 'keep') t = `You keep ${eur(v[4])} a year (${eur(v[4] / 12)} a month), after tax and estimated VAT.`;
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
  const pick = e => { const t = e.target.closest('[data-k]'); if (t) info(t.dataset.k); };
  $('.fl-draw').addEventListener('pointerover', pick);
  $('.fl-draw').addEventListener('click', pick);
  $('.fl-draw').addEventListener('pointerleave', () => info(null));
  let wasNarrow = null;
  new ResizeObserver(() => { const n = $('.fl-draw').clientWidth < 620; if (n !== wasNarrow) { wasNarrow = n; draw(shown || state()); } }).observe($('.fl-draw'));
  go(false);
})();
