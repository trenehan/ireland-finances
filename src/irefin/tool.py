"""Build report/tool.html: a personal comparison tool for a single PAYE employee.

The page is static: the tax engine is src/irefin/static/engine.js (a tested port of taxengine.py) and all data is
embedded from data/processed and data/rules. Nothing a visitor types leaves their browser.
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import pandas as pd

from . import taxengine as te
from .phase1 import PROCESSED

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs"
STATIC = Path(__file__).resolve().parent / "static"

RULE_FIELDS = [
    "std_rate", "higher_rate", "band_single", "income_tax_basis", "allowance_total_single_employee", "credit_total_single_employee",
    "usc_exempt", "usc_l1", "usc_r1", "usc_l2", "usc_r2", "usc_l3", "usc_r3", "usc_r4",
    "prsi_rate_employee", "prsi_ceiling", "prsi_exempt_first_weekly", "coverage", "confidence", "notes",
]


def _clean(v):
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def build_data() -> dict:
    rules = te.load_rules()
    d = {"rules": {int(y): {f: _clean(rules.loc[y, f]) for f in RULE_FIELDS} for y in rules.index}}
    lev = te.load_levies()
    d["levies"] = {}
    for y, g in lev.groupby("year"):
        d["levies"][int(y)] = [{k: _clean(v) for k, v in row.items() if k not in ("source", "notes", "regime", "confidence")} for row in g.to_dict("records")]
    cpi = pd.read_csv(PROCESSED / "cpi.csv").set_index("year")["cpi_avg"]
    d["cpi"] = {int(y): round(float(v), 6) for y, v in cpi.items()}
    tc = pd.read_csv(PROCESSED / "tax_composition.csv").set_index("year")["vat"]
    pc = pd.read_csv(PROCESSED / "household_income.csv").set_index("year")["personal_consumption_eur_m"]
    evat = (tc / pc * 100).dropna()
    d["effective_vat_pct"] = {int(y): round(float(v), 4) for y, v in evat.items()}
    c = pd.read_csv(PROCESSED / "cofog.csv")
    c = c[(c["level"] == 1)].dropna(subset=["eur_m"])
    d["cofog"] = {int(y): {r["name"]: round(float(r["eur_m"]), 1) for _, r in g.iterrows()} for y, g in c.groupby("year")}
    e = pd.read_csv(PROCESSED / "earnings_distribution.csv").set_index("year")
    d["earnings_percentiles"] = {int(y): {k: float(e.loc[y, k]) for k in ["p10", "p25", "p50", "p75", "p90", "p95"]} for y in e.index}
    h = pd.read_csv(PROCESSED / "housing.csv").set_index("year")
    a = pd.read_csv(PROCESSED / "affordability_long.csv").set_index("year")
    d["housing"] = {}
    for y in sorted(set(h.index) | set(a.index)):
        d["housing"][int(y)] = {
            "rent_dublin_monthly": _clean(h["rent_dublin_monthly"].get(y)),
            "rent_other_monthly": _clean(h["rent_other_counties_mean_monthly"].get(y)),
            "median_price": _clean(a["median_price_linked"].get(y)),
            "price_source": _clean(a["price_source"].get(y)),
            "mortgage_rate_pct": _clean(a["mortgage_rate_pct"].get(y)),
        }
    return d


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Your pay and tax, then and now</title>
<meta name="description" content="Enter a salary and see how Irish income tax, USC and PRSI treated it in any year since 1995, what it buys today, and where it sits among employees.">
<style>
:root{--bg:#fbfaf7;--card:#ffffff;--ink:#1d2330;--mute:#5d6678;--line:#e3e0d8;--accent:#1f5fbf;--warn:#a86a00}
@media (prefers-color-scheme: dark){:root{--bg:#12151c;--card:#1a1f29;--ink:#e8eaf0;--mute:#9aa3b5;--line:#2c3342;--accent:#6aa3ff;--warn:#f2b34d}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:980px;margin:0 auto;padding:0 16px 64px}
html{scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
h1{font-size:clamp(1.9rem,4.2vw,3rem);line-height:1.1;letter-spacing:-.02em;margin:10px 0 16px}
h2,#top{scroll-margin-top:64px}
.nav{position:sticky;top:0;z-index:40;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.nav-in{max-width:1360px;margin:0 auto;padding:0 16px;height:52px;display:flex;align-items:center;gap:16px;position:relative}
.brand{display:flex;align-items:center;gap:9px;color:var(--ink);text-decoration:none;font-weight:650;font-size:.95rem;white-space:nowrap}
.flag{display:flex;width:24px;height:16px;border-radius:4px;overflow:hidden;box-shadow:0 0 0 1px var(--line)}
.flag b{flex:1;background:#169b62}.flag b:nth-child(2){background:#fff}.flag b:nth-child(3){background:#ff883e}
.nav-links{display:flex;gap:2px;margin-left:auto}
.nav-links a{color:var(--mute);text-decoration:none;font-size:.82rem;padding:6px 8px;border-radius:999px;white-space:nowrap;transition:color .15s,background .15s}
.nav-links a:hover{color:var(--ink);background:var(--card)}
.nav-links a[aria-current]{color:#fff;background:#137a4f}
.nav-btn{display:none;margin-left:auto;font:inherit;font-size:.85rem;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:999px;padding:7px 14px;cursor:pointer}
.nav-btn::after{content:"";display:inline-block;width:6px;height:6px;margin-left:9px;border:solid currentColor;border-width:0 2px 2px 0;transform:translateY(-2px) rotate(45deg)}
@media (max-width:1279px){
  .nav-btn{display:block}
  .nav-links{display:none;position:absolute;top:48px;right:12px;flex-direction:column;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:8px;box-shadow:0 12px 32px rgba(0,0,0,.25);min-width:220px;max-height:calc(100vh - 70px);overflow-y:auto}
  .nav-links.open{display:flex}
  .nav-links a{font-size:.92rem;padding:10px 12px;border-radius:9px}
}
.hero{color:#f2f7f4;background:radial-gradient(900px 420px at 88% -10%,rgba(255,136,62,.22),transparent 65%),radial-gradient(900px 500px at 0% 110%,rgba(22,155,98,.35),transparent 65%),linear-gradient(135deg,#0a2a20,#0d1b22 70%);border-bottom:3px solid transparent;border-image:linear-gradient(90deg,#169b62 33.3%,#fff 33.3% 66.6%,#ff883e 66.6%) 1}
.hero-in{max-width:1200px;margin:0 auto;padding:56px 20px 52px;display:grid;grid-template-columns:1.08fr 1fr;gap:40px;align-items:center}
.eyebrow{margin:0;text-transform:uppercase;letter-spacing:.14em;font-size:.72rem;font-weight:600;color:#6fdcae}
.hero h1 em{font-style:normal;color:#ff9d5c}
.hero p.lede{color:#c4d3cc;font-size:1.08rem;max-width:54ch;margin:0 0 24px}
.hero-cta{display:flex;gap:10px;flex-wrap:wrap}
.btn{display:inline-block;padding:11px 20px;border-radius:999px;text-decoration:none;font-weight:600;font-size:.93rem;color:#f2f7f4;border:1px solid rgba(255,255,255,.28);transition:background .15s,transform .15s}
.btn:hover{background:rgba(255,255,255,.09);transform:translateY(-1px)}
.btn.primary{background:#169b62;border-color:#169b62}
.btn.primary:hover{background:#1bb071}
.hero-small{margin:22px 0 0;font-size:.78rem;color:#8fa59b;max-width:58ch}
.hero-art{margin:0;background:rgba(255,255,255,.045);border:1px solid rgba(255,255,255,.11);border-radius:20px;padding:18px 18px 10px;box-shadow:0 20px 50px rgba(0,0,0,.35)}
.hero-art svg{display:block;width:100%;height:auto}
.hero-art .draw{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 1.8s ease-out .2s forwards}
@keyframes draw{to{stroke-dashoffset:0}}
@media (prefers-reduced-motion:reduce){.hero-art .draw{animation:none;stroke-dashoffset:0}}
@media (max-width:880px){.hero-in{grid-template-columns:1fr;padding:36px 16px;gap:28px}}
.hero-art.ring{display:flex;gap:22px;align-items:center;padding:22px}
.hero-art.ring svg{width:46%;max-width:230px;flex:none}
.ring-key{flex:1;min-width:0;font-size:.84rem}
.ring-key div{display:flex;gap:8px;align-items:baseline;padding:6px 0;border-bottom:1px solid rgba(255,255,255,.09)}
.ring-key div:last-child{border:0}
.ring-key i{width:10px;height:10px;border-radius:3px;flex:none}
.ring-key span{color:#c4d3cc}
.ring-key b{margin-left:auto;font-variant-numeric:tabular-nums;white-space:nowrap}
@media (max-width:520px){.hero-art.ring{flex-direction:column}.hero-art.ring svg{width:70%}.ring-key{width:100%;flex:none}}
h2{font-size:1.25rem;margin:34px 0 6px}
p,li{max-width:72ch}
.lede{color:var(--mute)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin:12px 0;overflow-x:auto}
form{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}
label{display:block;font-size:.85rem;color:var(--mute);margin-bottom:4px}
input,select{width:100%;padding:9px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink);font:inherit}
input[type=range]{padding:0}
table{border-collapse:collapse;width:100%;font-size:.93rem}
th,td{text-align:right;padding:7px 10px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
th{color:var(--mute);font-weight:600}
.big{font-size:1.9rem;font-weight:700;line-height:1.1}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:12px 0}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}
.stat span{display:block;color:var(--mute);font-size:.84rem}
.note{color:var(--mute);font-size:.86rem}
.warn{border-left:4px solid var(--warn);padding:6px 12px;background:var(--card);margin:12px 0;font-size:.92rem}
.chart{position:relative;height:300px}
a{color:var(--accent)}
.hide{display:none}
</style>
</head>
<body>
<nav class="nav" aria-label="Sections">
  <div class="nav-in">
    <a class="brand" href="index.html"><i class="flag" aria-hidden="true"><b></b><b></b><b></b></i>Ireland&rsquo;s Finances</a>
    <button type="button" class="nav-btn" aria-expanded="false" aria-controls="nav-links"><span>Sections</span></button>
    <div class="nav-links" id="nav-links"><a href="index.html#s1">Your tax</a><a href="index.html#s2">GDP</a><a href="index.html#s3">Government</a><a href="index.html#s4">Costs</a><a href="index.html#s5">Housing</a><a href="index.html#s6">Hospitals</a><a href="index.html#s7">Poverty</a><a href="index.html#s8">Welfare</a><a href="index.html#s9">Europe</a><a href="index.html#conclusions">Conclusions</a><a href="index.html#s11">Method</a></div>
  </div>
</nav>
<header class="hero" id="top">
  <div class="hero-in">
    <div class="hero-text">
      <p class="eyebrow">Salary calculator &middot; 1995 to today</p>
      <h1>Your pay and tax, <em>then and now</em></h1>
      <p class="lede">Enter a salary and see how Irish tax treats it in any year since 1995, what it buys today, and how your pay compares with other employees.</p>
      <div class="hero-cta">
        <a class="btn primary" href="#calc">Enter your salary</a>
        <a class="btn" href="index.html">Read the full report</a>
      </div>
      <p class="hero-small">Calculated in your browser from Revenue, CSO and Eurostat data. Nothing you type is sent anywhere.</p>
    </div>
    <figure class="hero-art ring" id="hero_art"></figure>
  </div>
</header>
<main>
<div class="card" id="calc" style="margin-top:28px;scroll-margin-top:64px">
<form id="f" onsubmit="return false">
  <div><label for="salary">Gross salary per year (EUR)</label><input id="salary" type="number" min="0" step="500" value="100000"></div>
  <div><label for="year">In the euros of the year</label><select id="year"></select></div>
  <div><label for="mode">Compare other years using</label><select id="mode"><option value="real">The same buying power</option><option value="nominal">The same euro amount</option></select></div>
  <div><label for="tenure">You</label><select id="tenure"><option value="rent">Rent</option><option value="mortgage">Own with a mortgage</option><option value="own">Own outright</option></select></div>
  <div><label for="spend">Share of take-home spent: <b id="spendv">100%</b></label><input id="spend" type="range" min="0" max="100" value="100"></div>
</form>
<p class="note">Covers a single employee on PAYE with no children and standard credits only. Couples, children, self-employment, pension contributions, age-related reliefs (over 65 and 70), the renter's tax credit and medical-card rules are not modelled yet.</p>
</div>

<div id="coverage" class="warn hide"></div>

<h2 id="h_year">In the year you chose</h2>
<div class="stats" id="stats"></div>
<div class="card"><div class="chart"><canvas id="c_break"></canvas></div><p class="note" id="n_break"></p></div>

<h2>Someone like you, across time</h2>
<div class="card"><table id="t_time"></table><p class="note" id="n_time"></p></div>

<h2>How your pay compares</h2>
<div class="card" id="pos"></div>

<h2>Where your tax goes</h2>
<div class="card"><div class="chart"><canvas id="c_alloc"></canvas></div><p class="note" id="n_alloc"></p></div>

<h2>Housing against your pay</h2>
<div class="card"><div id="housing"></div></div>

<h2>What to keep in mind</h2>
<ul class="note">
<li>Rules come from Revenue and Department of Finance tables. For 2001 to 2010 the health levy, income levy and PRSI were derived from Eurostat data (medium confidence); 1995 to 2000 show income tax only. Some 2022 to 2025 PRSI values are inferred. Exact sources and notes are in <code>data/rules/tax_rules.csv</code>.</li>
<li>VAT is an estimate: take-home pay times the share you spend times the average VAT burden on household spending (VAT receipts divided by household consumption). Excise, motor tax and other charges are not included.</li>
<li>"Where your tax goes" spreads your tax in proportion to each function's share of total government spending. It does not mean your tax paid for any one service.</li>
<li>Pay percentiles are for annual earnings of employees (administrative data, 2011 onward) and include part-year and part-time work. House prices before 2005 are estimates. Rents exist from 2008.</li>
</ul>
<p class="small"><b>About this page.</b> Built from public data: CSO (PxStat), Eurostat, the Revenue Commissioners, the Department of Finance, the Department of Social Protection, the Department of Housing, the National Treatment Purchase Fund and the Central Bank of Ireland. Each dataset stays subject to its publisher's terms of reuse (CSO data is published under CC BY 4.0 and Eurostat data is reused with attribution). This is analysis for information only, not tax, legal or financial advice, and figures can be wrong or incomplete. Every known limit is listed on the page and in the project notes. Code (MIT) and analysis, rules and processed data (CC BY 4.0): <a href="https://github.com/trenehan/ireland-finances">github.com/trenehan/ireland-finances</a>.</p>
</main>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<script src="engine.js"></script>
<script>
const D = __DATA__;
const E = TaxEngine;
const css = getComputedStyle(document.documentElement);
const MUTE = css.getPropertyValue('--mute').trim(), LINE = css.getPropertyValue('--line').trim();
Chart.defaults.color = MUTE; Chart.defaults.borderColor = LINE;
const PAL = ['#1b9e77','#2a6fdb','#e07b00','#8c5bd1','#c0397f','#7d8597','#b5a000','#2aa9c8','#d1493f','#4a7c59'];
const fmt = n => n==null||Number.isNaN(n) ? 'n/a' : Math.round(n).toLocaleString('en-IE');
const ord = n => { const v=Math.round(n), t=v%100; const sfx=(t>=11&&t<=13)?'th':({1:'st',2:'nd',3:'rd'}[v%10]||'th'); return v+sfx; };
const pct = n => n==null||Number.isNaN(n) ? 'n/a' : n.toFixed(1)+'%';
const years = Object.keys(D.rules).map(Number).sort((a,b)=>a-b).filter(y=>y<=2026);
const $ = id => document.getElementById(id);
$('year').innerHTML = years.slice().reverse().map(y=>`<option value="${y}" ${y===2025?'selected':''}>${y}</option>`).join('');
let chBreak, chAlloc;

function cpi(y){ return D.cpi[y] ?? null; }
function compute(g, y){ return E.compute(g, y, D.rules, D.levies); }
function vatEstimate(net, y, share){ const e = D.effective_vat_pct[y]; return e==null||net==null ? null : net*share*e/100; }
function cofogShares(y){ const ys=Object.keys(D.cofog).map(Number).filter(v=>v<=y); const k=ys.length?Math.max(...ys):Math.min(...Object.keys(D.cofog).map(Number)); return {year:k, shares:D.cofog[k]}; }

function update(){
  const gross = Math.max(0, Number($('salary').value)||0), y = Number($('year').value), mode=$('mode').value, tenure=$('tenure').value, share=Number($('spend').value)/100;
  $('spendv').textContent = Math.round(share*100)+'%';
  const r = compute(gross, y);
  $('h_year').textContent = `In ${y}`;
  const cv = $('coverage');
  if(!r.complete){ cv.classList.remove('hide'); cv.textContent = `For ${y} only income tax is available (the rules for PRSI and levies in this year were not found). Take-home pay below is after income tax only, so it overstates what you would keep.`; }
  else if(r.confidence!=='high'){ cv.classList.remove('hide'); cv.textContent = `Confidence for ${y} is ${r.confidence}: ${D.rules[y].notes||''}`; }
  else cv.classList.add('hide');
  const net = r.complete ? r.net : r.net_income_tax_only;
  const vat = r.complete ? vatEstimate(r.net, y, share) : null;
  const k = cpi(y) ? cpi(2025)/cpi(y) : null;
  const stats = [
    ['Take-home pay', fmt(net)+' EUR', r.complete ? pct(net/gross*100)+' of gross' : 'after income tax only'],
    ['Income tax', fmt(r.income_tax)+' EUR', pct(r.income_tax/gross*100)],
    [y>=2011?'USC':'Health and income levies', r.complete ? fmt((r.usc||0)+r.levies)+' EUR' : 'n/a', r.complete ? pct(((r.usc||0)+r.levies)/gross*100) : ''],
    ['PRSI', r.complete ? fmt(r.prsi)+' EUR' : 'n/a', r.complete ? pct(r.prsi/gross*100) : ''],
    ['Total direct tax', r.complete ? fmt(r.total_direct)+' EUR' : 'n/a', r.complete ? pct(r.total_direct/gross*100)+' of gross' : ''],
    ['Estimated VAT', vat==null?'n/a':fmt(vat)+' EUR', 'if you spend '+Math.round(share*100)+'% of take-home'],
    ['Take-home in 2025 prices', k? fmt(net*k)+' EUR' : 'n/a', k? 'what it buys today' : 'no inflation data for this year'],
  ];
  $('stats').innerHTML = stats.map(s=>`<div class="stat"><span>${s[0]}</span><div class="big" style="font-size:1.35rem">${s[1]}</div><span>${s[2]}</span></div>`).join('');

  ring(gross, y, parts_(r, net, vat, y));

  // breakdown bar
  const parts = r.complete ? [['Take-home after VAT', net-(vat||0)],['Estimated VAT', vat||0],['Income tax', r.income_tax],[y>=2011?'USC':'Levies', (r.usc||0)+r.levies],['PRSI', r.prsi]] : [['Take-home (after income tax only)', net],['Income tax', r.income_tax]];
  if(chBreak) chBreak.destroy();
  chBreak = new Chart($('c_break'),{type:'bar',data:{labels:['Your '+fmt(gross)+' EUR'],datasets:parts.map((p,i)=>({label:p[0],data:[Math.max(0,p[1])],backgroundColor:PAL[i%PAL.length]}))},options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'bottom'}},scales:{x:{stacked:true,max:gross>0?gross:undefined,title:{display:true,text:'EUR'}},y:{stacked:true}}}});
  $('n_break').textContent = 'The bar adds up to your gross pay. VAT is paid out of take-home pay and is an estimate.';

  // across time
  const cmpYears = [1995,2000,2005,2010,2015,2020,2025,2026].filter(v=>D.rules[v]);
  const base = k? gross*k : null;  // real 2025 euro
  let rows = '<tr><th>Year</th><th>Gross</th><th>Income tax</th><th>USC / levies</th><th>PRSI</th><th>Take-home</th><th>Take-home (2025 prices)</th><th>Direct tax</th></tr>';
  for(const yy of cmpYears){
    let gy;
    if(mode==='real'){ if(base==null||!cpi(yy)) { continue; } gy = base*cpi(yy)/cpi(2025); } else gy = gross;
    const q = compute(gy, yy); const kk = cpi(yy)? cpi(2025)/cpi(yy):null;
    const nt = q.complete ? q.net : q.net_income_tax_only;
    rows += `<tr><td>${yy}${yy===y?' (yours)':''}</td><td>${fmt(gy)}</td><td>${fmt(q.income_tax)}</td><td>${q.complete?fmt((q.usc||0)+q.levies):'n/a'}</td><td>${q.complete?fmt(q.prsi):'n/a'}</td><td>${fmt(nt)}${q.complete?'':'*'}</td><td>${kk?fmt(nt*kk):'n/a'}${q.complete?'':'*'}</td><td>${q.complete?pct(q.total_direct/gy*100):'n/a'}</td></tr>`;
  }
  $('t_time').innerHTML = rows;
  $('n_time').textContent = (mode==='real' ? 'Gross pay in each year is your salary adjusted for consumer prices, so every row has the same buying power. ' : 'The same euro amount is taxed under each year\'s rules. ') + '* income tax only: PRSI and levies for that year are not available, so take-home is overstated.';

  // position
  const ep = D.earnings_percentiles[y];
  let pos = '';
  if(ep){
    const pc = E.percentile(gross, ep);
    pos += `<p>In ${y} the median employee earned <b>${fmt(ep.p50)} EUR</b> a year (10th percentile ${fmt(ep.p10)}, 90th ${fmt(ep.p90)}). Your ${fmt(gross)} EUR is <b>${pc.pct!=null? 'around the '+ord(pc.pct)+' percentile' : pc.text}</b>, ${(gross/ep.p50).toFixed(2)} times the median.</p>`;
    const ref = [2011,2015,2020,2025].filter(v=>D.earnings_percentiles[v] && v!==y && cpi(v) && k);
    if(ref.length){ pos += '<table><tr><th>Same buying power in</th><th>Equivalent gross</th><th>Median employee</th><th>Percentile</th></tr>' + ref.map(v=>{ const g2=base*cpi(v)/cpi(2025); const p2=E.percentile(g2, D.earnings_percentiles[v]); return `<tr><td>${v}</td><td>${fmt(g2)}</td><td>${fmt(D.earnings_percentiles[v].p50)}</td><td>${p2.pct!=null?ord(p2.pct):p2.text}</td></tr>`; }).join('') + '</table>'; }
  } else pos = '<p>Pay-distribution data is only available for 2011 to 2025. Choose a year in that range to see where your salary sits among employees.</p>';
  $('pos').innerHTML = pos;

  // allocation
  const alloc = cofogShares(y); const totalTax = r.complete ? r.total_direct + (vat||0) : r.income_tax;
  const names = Object.keys(alloc.shares); const tot = names.reduce((s,n)=>s+alloc.shares[n],0);
  const sorted = names.map(n=>[n, totalTax*alloc.shares[n]/tot]).sort((a,b)=>b[1]-a[1]);
  if(chAlloc) chAlloc.destroy();
  chAlloc = new Chart($('c_alloc'),{type:'bar',data:{labels:sorted.map(s=>s[0]),datasets:[{label:'EUR',data:sorted.map(s=>Math.round(s[1])),backgroundColor:PAL[1]}]},options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{title:{display:true,text:'EUR of your tax'}},y:{grid:{display:false}}}}});
  $('n_alloc').textContent = `Your ${r.complete?'direct tax plus estimated VAT':'income tax'} (${fmt(totalTax)} EUR) spread by each function's share of government spending in ${alloc.year}${alloc.year!==y?' (latest year with data)':''}. An illustration, not earmarking.`;

  // housing
  const hs = D.housing[y] || {};
  let hh = '';
  if(hs.median_price){ hh += `<p>The median house price in ${y} was about <b>${fmt(hs.median_price)} EUR</b>${hs.price_source && !/market-based/.test(hs.price_source)?' (an estimate)':''}, or <b>${(hs.median_price/net).toFixed(1)} times</b> your take-home pay.</p>`; }
  if(hs.mortgage_rate_pct!=null && hs.median_price){ const rr=hs.mortgage_rate_pct/1200, n=360, pay=0.9*hs.median_price*rr/(1-Math.pow(1+rr,-n)); hh += `<p>A 30-year mortgage for 90% of that price at the prevailing variable rate (${hs.mortgage_rate_pct.toFixed(2)}%) would cost about <b>${fmt(pay)} EUR a month</b>, <b>${pct(pay*12/net*100)}</b> of your take-home pay.</p>`; }
  if(hs.rent_dublin_monthly){ hh += `<p>Average rent on registered tenancies in ${y}: Dublin <b>${fmt(hs.rent_dublin_monthly)} EUR</b> a month (${pct(hs.rent_dublin_monthly*12/net*100)} of your take-home pay)${hs.rent_other_monthly?`, other counties (unweighted mean) ${fmt(hs.rent_other_monthly)} EUR (${pct(hs.rent_other_monthly*12/net*100)})`:''}.</p>`; }
  if(!hh) hh = '<p>No housing data for this year.</p>';
  $('housing').innerHTML = hh + `<p class="note">${tenure==='rent'?'As a renter, rent is the figure to watch.':tenure==='mortgage'?'With a mortgage, the repayment figure is the guide; your own rate and loan will differ.':'Owning outright, housing costs fall away apart from upkeep and property tax.'} Prices before 2005 are estimates and the earnings basis is your take-home pay, not household income.</p>`;
}
function parts_(r, net, vat, y){
  return r.complete ? [['Left after VAT', net-(vat||0), '#1b9e77'],['VAT (estimate)', vat||0, '#e05a9c'],['Income tax', r.income_tax, '#4d8df0'],[y>=2011?'USC':'Levies', (r.usc||0)+r.levies, '#f29a2e'],['PRSI', r.prsi, '#a77be6']]
                    : [['After income tax', net, '#1b9e77'],['Income tax', r.income_tax, '#4d8df0']];
}
// header graphic: where the entered salary goes, redrawn as the inputs change
function ring(gross, y, parts){
  const R=80, C=2*Math.PI*R; let off=0, o=`<circle cx="100" cy="100" r="${R}" fill="none" stroke="#fff" stroke-opacity=".08" stroke-width="26"/>`;
  if(gross>0) parts.forEach(p=>{ const len=Math.max(0,p[1])/gross*C; o+=`<circle cx="100" cy="100" r="${R}" fill="none" stroke="${p[2]}" stroke-width="26" stroke-dasharray="${len} ${C-len}" stroke-dashoffset="${-off}" transform="rotate(-90 100 100)"/>`; off+=len; });
  o+=`<text x="100" y="96" text-anchor="middle" fill="#f2f7f4" font-size="${gross>=1e6?22:27}" font-weight="750">\u20ac${fmt(gross)}</text><text x="100" y="118" text-anchor="middle" fill="#8fa59b" font-size="12">salary in ${y}</text>`;
  $('hero_art').innerHTML = `<svg viewBox="0 0 200 200" role="img" aria-label="Where a salary of ${fmt(gross)} euro goes in ${y}">${o}</svg><div class="ring-key">${parts.map(p=>`<div><i style="background:${p[2]}"></i><span>${p[0]}</span><b>\u20ac${fmt(p[1])}</b></div>`).join('')}</div>`;
}
(()=>{
  const box=$('nav-links'), btn=document.querySelector('.nav-btn');
  const close=()=>{ box.classList.remove('open'); btn.setAttribute('aria-expanded','false'); };
  btn.addEventListener('click', e=>{ e.stopPropagation(); btn.setAttribute('aria-expanded', String(box.classList.toggle('open'))); });
  document.addEventListener('click', e=>{ if(!box.contains(e.target)) close(); });
  document.addEventListener('keydown', e=>{ if(e.key==='Escape') close(); });
})();
['salary','year','mode','tenure','spend'].forEach(id=>$(id).addEventListener('input',update));
update();
</script>
</body>
</html>
"""


def build() -> list[Path]:
    REPORT.mkdir(exist_ok=True)
    data = build_data()
    page = TEMPLATE.replace("__DATA__", json.dumps(data, ensure_ascii=False, allow_nan=False))
    out = REPORT / "tool.html"
    out.write_text(page, encoding="utf-8")
    eng = REPORT / "engine.js"
    shutil.copyfile(STATIC / "engine.js", eng)
    return [out, eng]


if __name__ == "__main__":
    for p in build():
        print(p, p.stat().st_size, "bytes")
