"""Phase 2 pipeline: government accounts (revenue, spending, debt, COFOG), 1995+.

Outputs (data/processed): gov_accounts, tax_composition, cofog, gov_summary + manifest_phase2.json.
All money is EUR million, nominal, unless the column name says real/per_head/pct.
"""
from __future__ import annotations

import json

import pandas as pd

from . import cso, eurostat
from .phase1 import PROCESSED, START

G = "General Government transactions - "
GFA01_ITEMS = {
    G + "Revenue - ESA2010 Code (TR)": "revenue_total",
    G + "Revenue - Taxes - ESA2010 Code (D2 + D5 + D91)": "taxes",
    G + "Revenue - Social contributions - ESA2010 Code (D61)": "social_contributions",
    G + "Expenditure - ESA2010 Code (TE)": "expenditure_total",
    G + "Expenditure - Compensation of employees - ESA2010 Code (D1)": "exp_compensation_employees",
    G + "Expenditure - Interest (excluding FISIM) - ESA2010 Code (D41)": "exp_interest",
    G + "Expenditure - Subsidies - ESA2010 Code (D3)": "exp_subsidies",
    G + "Expenditure - Social benefits - ESA2010 Code (D62 + D632)": "exp_social_benefits",
    G + "Expenditure - Capital transfers - ESA2010 Code (D9)": "exp_capital_transfers",
    "General Government Surplus/Deficit - ESA2010 Code (B9)": "balance",
}
GFA03_ITEMS = {
    "Revenue - Taxes on products of which Value-Added Tax - ESA2010 Code (D211)": "vat",
    "Revenue - Income tax - ESA2010 Code (D51 part of)": "income_tax",
    "Revenue - Corporation tax - ESA2010 Code (D51 part of)": "corporation_tax",
    "Revenue - Indirect taxes (taxes on production and imports) - ESA2010 Code (D2)": "indirect_taxes_d2",
    "Revenue - Direct taxes - ESA2010 Code (D5)": "direct_taxes_d5",
    "Revenue - Capital taxes - ESA2010 Code (D91)": "capital_taxes",
    "Revenue - Total Social contributions - ESA2010 Code (D61)": "social_contributions",
    "Revenue - Total Taxes - ESA2010 Code (D2 + D5 + D91)": "taxes_total",
}
COFOG_COL = "Classification of the functions of government (COFOG 1999)"


def _pivot(df: pd.DataFrame, mapping: dict, name: str) -> pd.DataFrame:
    d = df[df["Item"].isin(mapping)].assign(series=lambda x: x["Item"].map(mapping))
    missing = set(mapping.values()) - set(d["series"])
    if missing:
        raise ValueError(f"{name}: items not found {missing}")
    w = d.assign(year=d["Year"].astype(int)).pivot(index="year", columns="series", values="value")
    return w[list(mapping.values())]


def gov_accounts() -> tuple[pd.DataFrame, list[dict]]:
    a = cso.load("GFA01")
    out = _pivot(a, GFA01_ITEMS, "GFA01")
    debt = eurostat.load("gov_10dd_edpt1", {})
    d = debt.assign(year=debt["Time"].astype(int)).set_index("year")["value"].rename("gross_debt")
    out = out.join(d)
    return out.reset_index(), [_p(a), _p(debt)]


def tax_composition() -> tuple[pd.DataFrame, list[dict]]:
    a = cso.load("GFA03")
    return _pivot(a, GFA03_ITEMS, "GFA03").reset_index(), [_p(a)]


def cofog() -> tuple[pd.DataFrame, list[dict]]:
    e = eurostat.load("gov_10a_exp", {})
    code_by_label = {}
    ds = json.loads((eurostat.RAW / "gov_10a_exp.json").read_text(encoding="utf-8"))
    for k, v in ds["dimension"]["cofog99"]["category"]["label"].items():
        code_by_label[v] = k
    e = e.assign(
        year=e["Time"].astype(int),
        code=e[COFOG_COL].map(code_by_label),
        name=e[COFOG_COL],
    )
    e["level"] = e["code"].map(lambda c: 0 if c == "TOTAL" else (1 if len(c) == 4 else 2))
    out = e[["year", "code", "name", "level", "value"]].rename(columns={"value": "eur_m"})
    return out.sort_values(["code", "year"]).reset_index(drop=True), [_p(e)]


def _p(d: pd.DataFrame) -> dict:
    return {k: d.attrs.get(k) for k in ("code", "title", "updated", "retrieved")}


def gov_summary(acc: pd.DataFrame) -> pd.DataFrame:
    """Join accounts with GDP/GNI*, population and CPI -> real (2025 prices), per head, % of GDP/GNI*."""
    na = pd.read_csv(PROCESSED / "national_accounts.csv")
    pop = pd.read_csv(PROCESSED / "population_migration.csv")[["year", "population_thousands"]]
    cpi = pd.read_csv(PROCESSED / "cpi.csv")[["year", "cpi_avg"]]
    d = acc.merge(na[["year", "gdp", "gni_star"]], on="year").merge(pop, on="year").merge(cpi, on="year")
    d["deflator_to_2025"] = d.loc[d.year == 2025, "cpi_avg"].iloc[0] / d["cpi_avg"]
    for col in ["revenue_total", "taxes", "expenditure_total", "exp_interest", "exp_social_benefits", "exp_compensation_employees", "gross_debt"]:
        d[f"{col}_real"] = d[col] * d["deflator_to_2025"]
        d[f"{col}_real_per_head"] = d[f"{col}_real"] / d["population_thousands"] * 1000
    for col in ["revenue_total", "expenditure_total", "taxes", "exp_interest", "gross_debt", "balance"]:
        d[f"{col}_pct_gdp"] = d[col] / d["gdp"] * 100
        d[f"{col}_pct_gni_star"] = d[col] / d["gni_star"] * 100
    d["interest_pct_revenue"] = d["exp_interest"] / d["revenue_total"] * 100
    return d


def build_all() -> dict:
    manifest = {}
    acc = None
    for name, fn in {"gov_accounts": gov_accounts, "tax_composition": tax_composition, "cofog": cofog}.items():
        df, prov = fn()
        df = df[df["year"] >= START].reset_index(drop=True)
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        manifest[name] = {"rows": len(df), "years": [int(df.year.min()), int(df.year.max())], "sources": prov}
        if name == "gov_accounts":
            acc = df
    s = gov_summary(acc)
    s.to_csv(PROCESSED / "gov_summary.csv", index=False)
    manifest["gov_summary"] = {"rows": len(s), "years": [int(s.year.min()), int(s.year.max())], "derived_from": ["gov_accounts", "national_accounts", "population_migration", "cpi"]}
    (PROCESSED / "manifest_phase2.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    for k, v in build_all().items():
        print(k, v["rows"], v["years"])
