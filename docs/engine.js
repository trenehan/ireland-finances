/* Irish PAYE tax engine (single employee, no children): JavaScript port of src/irefin/taxengine.py.
   Parity with the Python engine is tested in tests/test_tool.py. Rules come from data/rules/*.csv. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.TaxEngine = factory();
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  const has = (v) => v !== null && v !== undefined && !Number.isNaN(v);

  function incomeTax(gross, r) {
    const band = r.band_single;
    if (r.income_tax_basis === 'allowances') {
      const taxable = Math.max(0, gross - r.allowance_total_single_employee);
      return (r.std_rate / 100) * Math.min(taxable, band) + (r.higher_rate / 100) * Math.max(0, taxable - band);
    }
    const tax = (r.std_rate / 100) * Math.min(gross, band) + (r.higher_rate / 100) * Math.max(0, gross - band);
    return Math.max(0, tax - r.credit_total_single_employee);
  }

  function usc(gross, r) {
    if (!has(r.usc_l1)) return null;
    if (gross <= r.usc_exempt) return 0;
    const edges = [0, r.usc_l1, r.usc_l2, r.usc_l3, Infinity];
    const rates = [r.usc_r1, r.usc_r2, r.usc_r3, r.usc_r4];
    let total = 0;
    for (let i = 0; i < 4; i++) if (gross > edges[i]) total += ((Math.min(gross, edges[i + 1]) - edges[i]) * rates[i]) / 100;
    return total;
  }

  function prsi(gross, r) {
    if (!has(r.prsi_rate_employee)) return null;
    let base = has(r.prsi_ceiling) ? Math.min(gross, r.prsi_ceiling) : gross;
    if (has(r.prsi_exempt_first_weekly)) base = Math.max(0, base - 52 * r.prsi_exempt_first_weekly);
    return (base * r.prsi_rate_employee) / 100;
  }

  function leviesAndPrsi(gross, rows) {
    let lev = 0, pr = 0;
    for (const q of rows) {
      const health = gross > q.health_threshold_annual ? (q.health_rate / 100) * gross : 0;
      let il = 0;
      if (q.il_r1 > 0) {
        il = (q.il_r1 / 100) * Math.min(gross, q.il_l1) + (q.il_r2 / 100) * Math.max(0, Math.min(gross, q.il_l2) - q.il_l1) + (q.il_r3 / 100) * Math.max(0, gross - q.il_l2);
      }
      let base = has(q.prsi_ceiling) ? Math.min(gross, q.prsi_ceiling) : gross;
      base = Math.max(0, base - 52 * q.prsi_exempt_weekly);
      lev += q.weight * (health + il);
      pr += q.weight * (q.prsi_rate / 100) * base;
    }
    return { levies: lev, prsi: pr };
  }

  /* rules: {year: row}, levies: {year: [rows]} */
  function compute(gross, year, rules, levies) {
    const r = rules[year];
    if (!r) throw new Error('No rules for ' + year);
    const complete = r.coverage === 'complete';
    const it = incomeTax(gross, r);
    let res = { year, gross, income_tax: it, usc: null, prsi: null, levies: 0, coverage: r.coverage, confidence: r.confidence, complete };
    if (complete && !has(r.usc_l1)) {
      const rows = levies[year];
      if (!rows) throw new Error(year + ': complete but no levy rows');
      const lv = leviesAndPrsi(gross, rows);
      res.usc = 0; res.prsi = lv.prsi; res.levies = lv.levies;
    } else if (complete) {
      res.usc = usc(gross, r); res.prsi = prsi(gross, r);
    }
    res.total_direct = complete ? res.income_tax + (res.usc || 0) + res.levies + res.prsi : null;
    res.net = complete ? gross - res.total_direct : null;
    res.net_income_tax_only = gross - it;
    return res;
  }

  /* percentile of an annual earnings figure given {p10,p25,p50,p75,p90,p95}: piecewise-linear between points */
  function percentile(value, p) {
    const pts = [[10, p.p10], [25, p.p25], [50, p.p50], [75, p.p75], [90, p.p90], [95, p.p95]];
    if (value <= pts[0][1]) return { pct: null, text: 'below the 10th percentile' };
    if (value >= pts[5][1]) return { pct: null, text: 'in the top 5%' };
    for (let i = 0; i < 5; i++) {
      const [a, va] = pts[i], [b, vb] = pts[i + 1];
      if (value >= va && value <= vb) return { pct: a + ((value - va) / (vb - va)) * (b - a), text: null };
    }
    return { pct: null, text: '' };
  }

  return { compute, incomeTax, usc, prsi, leviesAndPrsi, percentile };
});
