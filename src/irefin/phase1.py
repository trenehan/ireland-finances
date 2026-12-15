"""Phase 1 pipeline: national accounts, population/migration, CPI, earnings (1995+).

Each builder returns a tidy DataFrame; `build_all` writes CSVs plus a provenance manifest.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import cso

PROCESSED = cso.ROOT / "data" / "processed"
START = 1995


def _prov(*dfs: pd.DataFrame) -> list[dict]:
    return [
        {k: d.attrs.get(k) for k in ("code", "title", "updated", "retrieved")} for d in dfs
    ]


def national_accounts() -> tuple[pd.DataFrame, list[dict]]:
    """GDP, GNP, GNI, GNI* (EUR million, current prices) and GNI* at constant prices."""
    cur = cso.load("NA001")
    con = cso.load("NA002")
    pick = {
        "1. Gross domestic product at current market prices - ESA code (B.1*g)": "gdp",
        "3. Gross national product at current market prices": "gnp",
        "6. Gross national income at current market prices - ESA code (B.5*g)": "gni",
        "10. Modified gross national income at current market prices": "gni_star",
    }
    c = cur[cur["Item"].isin(pick)].assign(series=lambda d: d["Item"].map(pick))
    wide = c.pivot(index="Year", columns="series", values="value")
    k = con[con["Item"].str.startswith("Modified gross national income")]
    wide["gni_star_constant"] = k.set_index("Year")["value"]
    wide.index = wide.index.astype(int)
    wide.index.name = "year"
    wide["gdp_to_gni_star"] = wide["gdp"] / wide["gni_star"]
    return wide.reset_index(), _prov(cur, con)


def population_migration() -> tuple[pd.DataFrame, list[dict]]:
    """Population (April, all ages, both sexes) and migration flows (all countries)."""
    pop = cso.load("PEA01")
    p = pop[(pop["Age Group"] == "All ages") & (pop["Sex"] == "Both sexes")]
    p = p.set_index(p["Year"].astype(int))["value"].rename("population_thousands")
    mig = cso.load("PEA18")
    m = mig[(mig["Sex"] == "Both sexes") & (mig["Country"] == "All countries")]
    m = m.assign(Year=m["Year"].astype(int)).pivot(
        index="Year", columns="Origin or Destination", values="value"
    )
    m = m.rename(
        columns={
            "Immigrants: All origins": "immigrants_thousands",
            "Emigrants: All destinations": "emigrants_thousands",
            "Net migration": "net_migration_thousands",
        }
    )
    out = pd.concat([p, m], axis=1).rename_axis("year").reset_index()
    return out, _prov(pop, mig)


def cpi() -> tuple[pd.DataFrame, list[dict]]:
    """All-items CPI. Monthly (base Dec 2023=100) and annual average, with a 12m inflation rate."""
    raw = cso.load("CPM01")
    s = raw[
        (raw["Commodity Group"] == "All items")
        & (raw["Statistic"] == "Consumer Price Index (Base Dec 2023=100)")
    ].copy()
    s["date"] = pd.to_datetime(s["Month"], format="%Y %B")
    s = s.dropna(subset=["value"]).sort_values("date")
    s["year"] = s["date"].dt.year
    n = s.groupby("year")["value"].transform("count")
    s = s[n == 12]  # only complete years so annual averages are comparable
    annual = s.groupby("year")["value"].mean().rename("cpi_avg").reset_index()
    annual["inflation_pct"] = annual["cpi_avg"].pct_change() * 100
    return annual, _prov(raw)


def earnings() -> tuple[pd.DataFrame, list[dict]]:
    """Average weekly earnings (EUR) from two CSO surveys, plus compensation per employee.

    The old survey (1996-2006, firms with 10+ persons) and the new EHECS survey (2008+, all
    employers) are different surveys: levels are NOT comparable across the break, and 2007 is
    not published in either. `survey` marks which one each row came from.
    """
    old = cso.load("QIMA1")
    o = old[
        (old["Type of Employee"] == "All Employees")
        & (old["Size of Firm (Number of Persons Engaged)"] == "All Firms with 10 or more Persons Engaged")
    ]
    old_df = pd.DataFrame(
        {"year": o["Year"].astype(int), "avg_weekly_earnings": o["value"], "survey": "QIMA1 (10+ persons, to 2006)"}
    )
    new = cso.load("EHA05")
    n = new[
        (new["Statistic"] == "Average Total Earnings")
        & (new["Type of Employment"] == "All employment status")
        & (new["NACE Rev 2 Economic Sector"] == "All NACE economic sectors")
    ]
    new_df = pd.DataFrame(
        {"year": n["Year"].astype(int), "avg_annual_earnings": n["value"], "survey": "EHA05 (EHECS, 2008+)"}
    )
    new_df["avg_weekly_earnings"] = new_df["avg_annual_earnings"] / 52
    sv = pd.concat([old_df, new_df.drop(columns="avg_annual_earnings")]).sort_values("year")

    comp = cso.load("NAQ08")
    emp = cso.load("NAQ09")
    c = comp[
        (comp["Statistic"] == "Compensation of Employees at Current Prices")
        & (comp["NACE Rev. 2 Sector"] == "All Sectors")
        & (comp["Item"] == "Compensation of employees (D.1)")
    ].copy()
    c["year"] = c["Quarter"].str[:4].astype(int)
    cy = c.groupby("year")["value"].agg(["sum", "count"])
    cy = cy[cy["count"] == 4]["sum"].rename("compensation_eur_m")
    e = emp[
        (emp["Statistic"] == "Persons in Employment")
        & (emp["NACE Rev. 2 Sector"] == "All Sectors")
        & (emp["Employment Status"] == "Employees")
    ].copy()
    e["year"] = e["Quarter"].str[:4].astype(int)
    ey = e.groupby("year")["value"].agg(["mean", "count"])
    ey = ey[ey["count"] == 4]["mean"].rename("employees_thousands")
    comp_df = pd.concat([cy, ey], axis=1).dropna()
    comp_df["compensation_per_employee_eur"] = comp_df["compensation_eur_m"] / comp_df["employees_thousands"] * 1000
    out = sv.merge(comp_df.reset_index(), on="year", how="outer").sort_values("year")
    return out, _prov(old, new, comp, emp)


BUILDERS = {
    "national_accounts": national_accounts,
    "population_migration": population_migration,
    "cpi": cpi,
    "earnings": earnings,
}


def build_all() -> dict:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, fn in BUILDERS.items():
        df, prov = fn()
        df = df[df["year"] >= START].reset_index(drop=True)
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        manifest[name] = {
            "rows": len(df),
            "years": [int(df["year"].min()), int(df["year"].max())],
            "columns": list(df.columns),
            "sources": prov,
        }
    (PROCESSED / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    for k, v in build_all().items():
        print(k, v["rows"], v["years"])
