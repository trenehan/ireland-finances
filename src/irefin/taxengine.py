"""Irish PAYE tax engine for a single employee with no children, driven by the sourced rules tables.

Rules live in data/rules/ (every row has sources, confidence and notes):
  tax_rules.csv              income tax, USC and PRSI (2011+); income tax only before that
  levies_prsi_2001_2010.csv  health levy, income levy (2009-10) and PRSI for 2001-2010, DERIVED from
                             Eurostat net earnings and cross-checked at five earnings levels
The engine refuses to report a net pay for years whose coverage is not `complete`, returning income tax only.
Before 1999 allowances are deducted from income and the rate band applies to taxable income; from 1999
allowances became credits and the band applies to gross income.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RULES_PATH = ROOT / "data" / "rules" / "tax_rules.csv"
LEVIES_PATH = ROOT / "data" / "rules" / "levies_prsi_2001_2010.csv"
VAT_PATH = ROOT / "data" / "rules" / "vat_standard_rate.csv"


def load_rules() -> pd.DataFrame:
    return pd.read_csv(RULES_PATH).set_index("year")


def load_levies() -> pd.DataFrame:
    return pd.read_csv(LEVIES_PATH)


def load_vat() -> pd.Series:
    return pd.read_csv(VAT_PATH).set_index("year")["vat_standard_effective_pct"]


@dataclass
class TaxResult:
    year: int
    gross: float
    income_tax: float
    usc: float | None
    prsi: float | None
    coverage: str
    confidence: str
    levies: float = 0.0  # health levy + income levy (2001-2010), included in total_direct

    @property
    def complete(self) -> bool:
        return self.coverage == "complete"

    @property
    def total_direct(self) -> float | None:
        return None if not self.complete else self.income_tax + (self.usc or 0.0) + self.levies + self.prsi

    @property
    def net(self) -> float | None:
        return None if not self.complete else self.gross - self.total_direct

    @property
    def net_income_tax_only(self) -> float:
        return self.gross - self.income_tax


def income_tax(gross: float, r: pd.Series) -> float:
    """Standard/higher-rate income tax for a single employee.

    credits basis (1999+): rates apply to gross income up to the band, less personal + PAYE credits.
    allowances basis (before 1999): allowances come off income first and the band applies to taxable income."""
    band = r["band_single"]
    if r.get("income_tax_basis", "credits") == "allowances":
        taxable = max(0.0, gross - r["allowance_total_single_employee"])
        return r["std_rate"] / 100 * min(taxable, band) + r["higher_rate"] / 100 * max(0.0, taxable - band)
    tax = r["std_rate"] / 100 * min(gross, band) + r["higher_rate"] / 100 * max(0.0, gross - band)
    return max(0.0, tax - r["credit_total_single_employee"])


def usc(gross: float, r: pd.Series) -> float | None:
    """Universal Social Charge (2011+). Nil at or below the exemption threshold; otherwise bands apply to all income."""
    if pd.isna(r["usc_l1"]):
        return None
    if gross <= r["usc_exempt"]:
        return 0.0
    edges = [0.0, r["usc_l1"], r["usc_l2"], r["usc_l3"], float("inf")]
    rates = [r["usc_r1"], r["usc_r2"], r["usc_r3"], r["usc_r4"]]
    total = 0.0
    for lo, hi, rate in zip(edges[:-1], edges[1:], rates):
        if gross > lo:
            total += (min(gross, hi) - lo) * rate / 100
    return total


def prsi(gross: float, r: pd.Series) -> float | None:
    """Employee Class A PRSI (2011+ from the rules table). Flat rate on pay above any weekly exemption, up to
    any ceiling; the low-income exemption and the 352-424/wk tapered credit are not modelled."""
    if pd.isna(r["prsi_rate_employee"]):
        return None
    base = gross if pd.isna(r["prsi_ceiling"]) else min(gross, r["prsi_ceiling"])
    if "prsi_exempt_first_weekly" in r.index and pd.notna(r["prsi_exempt_first_weekly"]):
        base = max(0.0, base - 52 * r["prsi_exempt_first_weekly"])  # first EUR127 a week exempt (to 2012)
    return base * r["prsi_rate_employee"] / 100


def levies_and_prsi(gross: float, year: int, levies: pd.DataFrame) -> tuple[float, float] | None:
    """Health levy + income levy, and PRSI, for 2001-2010 (time-weighted across 2009's two regimes)."""
    rows = levies[levies["year"] == year]
    if rows.empty:
        return None
    lev = pr = 0.0
    for _, q in rows.iterrows():
        w = q["weight"]
        health = q["health_rate"] / 100 * gross if gross > q["health_threshold_annual"] else 0.0
        il = 0.0
        if q["il_r1"] > 0:
            l1, l2 = q["il_l1"], q["il_l2"]
            il = q["il_r1"] / 100 * min(gross, l1) + q["il_r2"] / 100 * max(0.0, min(gross, l2) - l1) + q["il_r3"] / 100 * max(0.0, gross - l2)
        base = min(gross, q["prsi_ceiling"]) if pd.notna(q["prsi_ceiling"]) else gross
        base = max(0.0, base - 52 * q["prsi_exempt_weekly"])
        lev += w * (health + il)
        pr += w * q["prsi_rate"] / 100 * base
    return lev, pr


def compute(gross: float, year: int, rules: pd.DataFrame | None = None, levies: pd.DataFrame | None = None) -> TaxResult:
    rules = load_rules() if rules is None else rules
    r = rules.loc[year]
    complete = r["coverage"] == "complete"
    it = income_tax(gross, r)
    if complete and r["usc_l1"] is not None and pd.isna(r["usc_l1"]):  # 2001-2010: levies replace USC
        lv = levies_and_prsi(gross, year, load_levies() if levies is None else levies)
        if lv is None:
            raise ValueError(f"{year}: marked complete but no levy/PRSI rows")
        return TaxResult(year, gross, it, 0.0, lv[1], r["coverage"], r["confidence"], levies=lv[0])
    return TaxResult(year, gross, it, usc(gross, r) if complete else None, prsi(gross, r) if complete else None, r["coverage"], r["confidence"])


def entry_point(year: int, rules: pd.DataFrame | None = None) -> float:
    """Gross income at which income tax first becomes payable (credits / standard rate, or allowances)."""
    rules = load_rules() if rules is None else rules
    r = rules.loc[year]
    if r.get("income_tax_basis", "credits") == "allowances":
        return float(r["allowance_total_single_employee"])
    return r["credit_total_single_employee"] / (r["std_rate"] / 100)
