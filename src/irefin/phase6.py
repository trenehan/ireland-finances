"""Phase 6: the tax journey. Where a salary's tax goes and what is left, 1995-2025 (net pay from 2001).

Outputs (data/processed): tax_journey, tax_allocation, manifest_phase6.json.

Two modes per year:
  fixed_real_2025   the same buying-power salary in every year (nominal = salary x CPI(year)/CPI(2025))
  median_employee   the median annual earnings of employees (CSO administrative data, 2011+)

Allocation of tax paid across public spending is ILLUSTRATIVE and proportional: total direct plus
estimated indirect tax is spread over government functions in proportion to each function's share of
total government spending that year. It does not say a euro of income tax paid for a particular service.
"""
from __future__ import annotations

import json

import pandas as pd

from . import taxengine as te
from .phase1 import PROCESSED

SALARIES_REAL_2025 = [30_000, 50_000, 100_000, 150_000]
CONSUMPTION_SHARE_DEFAULT = 1.0  # share of net pay spent; 1.0 is an upper bound for indirect tax paid


def _frames() -> dict[str, pd.DataFrame]:
    return {
        "cpi": pd.read_csv(PROCESSED / "cpi.csv").set_index("year"),
        "tax_comp": pd.read_csv(PROCESSED / "tax_composition.csv").set_index("year"),
        "hh": pd.read_csv(PROCESSED / "household_income.csv").set_index("year"),
        "housing": pd.read_csv(PROCESSED / "housing.csv").set_index("year"),
        "earn": pd.read_csv(PROCESSED / "earnings_distribution.csv").set_index("year"),
        "cofog": pd.read_csv(PROCESSED / "cofog.csv"),
    }


def effective_vat_rate(f: dict[str, pd.DataFrame]) -> pd.Series:
    """VAT receipts / personal consumption (national accounts): the average VAT burden on a euro spent
    (below the statutory rate because of zero and reduced rates and exempt items). 2000+."""
    return (f["tax_comp"]["vat"] / f["hh"]["personal_consumption_eur_m"] * 100).dropna().rename("effective_vat_pct_of_consumption")


def journey(consumption_share: float = CONSUMPTION_SHARE_DEFAULT) -> pd.DataFrame:
    f = _frames()
    rules = te.load_rules()
    evat = effective_vat_rate(f)
    cpi = f["cpi"]["cpi_avg"]
    k2025 = cpi.loc[2025]
    rows = []
    for year in range(1995, 2026):
        if year not in rules.index:
            continue
        scenarios = [(f"real_{s}", s, s * cpi.loc[year] / k2025) for s in SALARIES_REAL_2025]
        if year in f["earn"].index:
            scenarios.append(("median_employee", None, float(f["earn"].loc[year, "p50"])))
        for name, real_target, gross in scenarios:
            t = te.compute(gross, year, rules)
            row = {
                "year": year,
                "scenario": name,
                "salary_2025_prices": real_target if real_target else gross * k2025 / cpi.loc[year],
                "gross_nominal": round(gross, 2),
                "income_tax": round(t.income_tax, 2),
                "usc": None if t.usc is None else round(t.usc, 2),
                "levies": None if not t.complete else round(t.levies, 2),  # health + income levy, 2001-2010
                "prsi": None if t.prsi is None else round(t.prsi, 2),
                "total_direct_tax": None if t.total_direct is None else round(t.total_direct, 2),
                "net_pay": None if t.net is None else round(t.net, 2),
                "net_pay_if_income_tax_only": round(t.net_income_tax_only, 2),
                "coverage": t.coverage,
                "confidence": t.confidence,
            }
            if t.complete:
                row["direct_tax_pct_gross"] = row["total_direct_tax"] / gross * 100
                row["net_pay_2025_prices"] = row["net_pay"] * k2025 / cpi.loc[year]
                if year in evat.index:
                    spend = row["net_pay"] * consumption_share
                    row["vat_estimate"] = round(spend * evat.loc[year] / 100, 2)
                    row["total_tax_estimate"] = row["total_direct_tax"] + row["vat_estimate"]
                    row["total_tax_pct_gross"] = row["total_tax_estimate"] / gross * 100
                    row["consumption_share_assumed"] = consumption_share
                h = f["hh"]
                if year in f["housing"].index and pd.notna(f["housing"].loc[year].get("rent_dublin_monthly")):
                    row["dublin_rent_pct_of_net_pay"] = f["housing"].loc[year, "rent_dublin_monthly"] * 12 / row["net_pay"] * 100
                if year in f["housing"].index and pd.notna(f["housing"].loc[year].get("median_price_all")):
                    row["median_house_price_to_net_pay"] = f["housing"].loc[year, "median_price_all"] / row["net_pay"]
            rows.append(row)
    return pd.DataFrame(rows)


def allocation(j: pd.DataFrame) -> pd.DataFrame:
    """Spread each complete year's estimated total tax across government functions (COFOG level 1)."""
    f = _frames()
    c = f["cofog"]
    c = c[c["level"] == 1]
    out = []
    last_cofog_year = int(c.dropna(subset=["eur_m"])["year"].max())  # latest year with spending data (2025 is empty)
    for _, row in j[j["total_tax_estimate"].notna()].iterrows():
        yr = int(row["year"])
        use = min(yr, last_cofog_year)
        shares = c[c["year"] == use].set_index("name")["eur_m"].dropna()
        if shares.empty:
            continue
        shares = shares / shares.sum()
        for name, s in shares.items():
            out.append(
                {
                    "year": yr,
                    "scenario": row["scenario"],
                    "function": name,
                    "share_of_spending_pct": s * 100,
                    "euro": row["total_tax_estimate"] * s,
                    "shares_year_used": use,
                }
            )
    return pd.DataFrame(out)


def build_all() -> dict:
    j = journey()
    j.to_csv(PROCESSED / "tax_journey.csv", index=False)
    a = allocation(j)
    a.to_csv(PROCESSED / "tax_allocation.csv", index=False)
    rules = te.load_rules()
    manifest = {
        "tax_journey": {"rows": len(j), "years": [int(j.year.min()), int(j.year.max())], "complete_years": sorted(int(y) for y in j[j.coverage == "complete"].year.unique())},
        "tax_allocation": {"rows": len(a), "years": [int(a.year.min()), int(a.year.max())]},
        "rules_file": "data/rules/tax_rules.csv",
        "rules_coverage": rules["coverage"].value_counts().to_dict(),
        "consumption_share_default": CONSUMPTION_SHARE_DEFAULT,
    }
    (PROCESSED / "manifest_phase6.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(build_all(), indent=2))
