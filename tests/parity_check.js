// Usage: node parity_check.js <engine.js> <data.json> <cases.json>  -> prints JSON results from the JS engine
const fs = require('fs');
const E = require(process.argv[2]);
const D = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const cases = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
const rules = {}, levies = {};
for (const [y, r] of Object.entries(D.rules)) rules[y] = r;
for (const [y, r] of Object.entries(D.levies)) levies[y] = r;
const out = cases.map(([year, gross]) => {
  const r = E.compute(gross, year, rules, levies);
  return { year, gross, income_tax: r.income_tax, usc: r.usc, prsi: r.prsi, levies: r.levies, net: r.net, total_direct: r.total_direct, complete: r.complete };
});
const pct = [[30000, {p10: 12000, p25: 20000, p50: 33000, p75: 50000, p90: 75000, p95: 100000}], [8000, {p10: 12000, p25: 20000, p50: 33000, p75: 50000, p90: 75000, p95: 100000}], [150000, {p10: 12000, p25: 20000, p50: 33000, p75: 50000, p90: 75000, p95: 100000}], [33000, {p10: 12000, p25: 20000, p50: 33000, p75: 50000, p90: 75000, p95: 100000}]]
  .map(([v, p]) => E.percentile(v, p));
console.log(JSON.stringify({ results: out, percentiles: pct }));
