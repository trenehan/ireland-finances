"""Phase 3 pipeline: household reality (living costs, median income, housing, affordability ratios).

Outputs (data/processed): cpi_groups, cpi_detail, household_income, housing, affordability
+ manifest_phase3.json. Series breaks and estimated values are flagged in columns, never hidden.
"""
from __future__ import annotations

import json

import pandas as pd

from . import cso
from .phase1 import PROCESSED, START

COUNTIES = [
    "Carlow", "Cavan", "Clare", "Cork", "Donegal", "Dublin", "Galway", "Kerry", "Kildare", "Kilkenny",
    "Laois", "Leitrim", "Limerick", "Longford", "Louth", "Mayo", "Meath", "Monaghan", "Offaly",
    "Roscommon", "Sligo", "Tipperary", "Waterford", "Westmeath", "Wexford", "Wicklow",
]

CPI_DETAIL_ITEMS = {
    "Food": "food",
    "Private rents": "rent_private",
    "Local authority rents": "rent_local_authority",
    "Mortgage interest": "mortgage_interest",
    "Electricity": "electricity",
    "Gas": "gas",
    "Liquid fuels (home heating oil)": "heating_oil",
    "Doctors' fees": "doctors_fees",
    "Hospital services": "hospital_services",
    "Insurance connected with health": "health_insurance",
    "Motor car insurance": "motor_insurance",
    "Fuels and lubricants for personal transport equipment": "motor_fuel",
    "Bus fares": "bus_fares",
    "Tertiary education": "tertiary_education",
    "Childcare": "childcare",
}


def _p(d: pd.DataFrame) -> dict:
    return {k: d.attrs.get(k) for k in ("code", "title", "updated", "retrieved")}


def _annual_avg(df: pd.DataFrame, group_col: str, value_col: str = "value") -> pd.DataFrame:
    """Average monthly index over complete calendar years only."""
    d = df.dropna(subset=[value_col]).copy()
    d["date"] = pd.to_datetime(d["Month"], format="%Y %B")
    d["year"] = d["date"].dt.year
    g = d.groupby([group_col, "year"])[value_col].agg(["mean", "count"]).reset_index()
    g = g[g["count"] == 12]
    return g.pivot(index="year", columns=group_col, values="mean")


def cpi_groups() -> tuple[pd.DataFrame, list[dict]]:
    """Annual-average CPI by main spending group (base Dec 2023=100), 1997+."""
    raw = cso.load("CPM20")
    s = raw[raw["Statistic"] == "Consumer Price Index (Base Month December 2023 = 100)"]
    w = _annual_avg(s, "Commodity Group")
    w.columns = [c.lower().replace(",", "").replace(" ", "_") for c in w.columns]
    return w.reset_index(), [_p(raw)]


def cpi_detail() -> tuple[pd.DataFrame, list[dict]]:
    """Annual-average CPI for specific costs (rent, energy, childcare, insurance...), 2003+.

    `<item>` = index as published; `<item>_rel` = item relative to all-items CPI, 2003=100
    (above 100 means that cost rose faster than prices in general).
    """
    raw = cso.load("CPM18")
    s = raw[raw["Statistic"] == "Consumer Price Index"]
    items = list(CPI_DETAIL_ITEMS) + ["All items"]
    w = _annual_avg(s[s["Detailed Sub Indices"].isin(items)], "Detailed Sub Indices")
    missing = set(items) - set(w.columns)
    if missing:
        raise ValueError(f"CPM18 items missing/incomplete: {missing}")
    out = pd.DataFrame(index=w.index)
    out["all_items"] = w["All items"]
    for label, key in CPI_DETAIL_ITEMS.items():
        out[key] = w[label]
        rel = w[label] / w["All items"]
        out[f"{key}_rel"] = rel / rel.loc[2003] * 100
    return out.reset_index(), [_p(raw)]


def household_income() -> tuple[pd.DataFrame, list[dict]]:
    """Median equivalised disposable income (from the 60% at-risk-of-poverty threshold / 0.6),
    plus per-head national disposable income and personal consumption (1995+).

    SILC series: 2005-2019 (SIA22) and 2020-2025 (SIA76) are separate CSO publications
    (`silc_break` marks the switch). Years are SILC survey years (income refers largely to the
    previous calendar year). No consistent CSO median-income series exists before 2005
    (ECHP era), so earlier years are blank.
    """
    old = cso.load("SIA22")
    o = old[old["Statistic"].str.contains("60% of Median Income") & ~old["Statistic"].str.contains("Illustrative")]
    new = cso.load("SIA76")
    n = new[new["Statistic"] == "At Risk of Poverty Threshold: 60% of Median Income"]
    thr = pd.concat(
        [
            pd.DataFrame({"year": o["Year"].astype(int), "arop60_threshold": o["value"], "silc_series": "SIA22 (2005-2019)"}),
            pd.DataFrame({"year": n["Year"].astype(int), "arop60_threshold": n["value"], "silc_series": "SIA76 (2020+)"}),
        ]
    ).drop_duplicates("year").sort_values("year")
    thr["median_equiv_disp_income"] = thr["arop60_threshold"] / 0.6
    thr["silc_break"] = thr["year"] == 2020

    na = cso.load("NA009")
    gn = na[na["Item"].str.contains("Gross national disposable income")].assign(year=lambda d: d["Year"].astype(int))
    pc = na[na["Item"].str.contains("Personal consumption")].assign(year=lambda d: d["Year"].astype(int))
    macro = pd.DataFrame(
        {
            "gndi_eur_m": gn.set_index("year")["value"],
            "personal_consumption_eur_m": pc.set_index("year")["value"],
        }
    ).reset_index()
    pop = pd.read_csv(PROCESSED / "population_migration.csv")[["year", "population_thousands"]]
    cpi = pd.read_csv(PROCESSED / "cpi.csv")[["year", "cpi_avg"]]
    out = macro.merge(pop, on="year").merge(cpi, on="year").merge(thr, on="year", how="left")
    k = out.loc[out.year == 2025, "cpi_avg"].iloc[0] / out["cpi_avg"]
    out["gndi_per_head"] = out["gndi_eur_m"] / out["population_thousands"] * 1000
    out["gndi_per_head_real_2025"] = out["gndi_per_head"] * k
    out["personal_consumption_per_head_real_2025"] = out["personal_consumption_eur_m"] / out["population_thousands"] * 1000 * k
    out["median_equiv_disp_income_real_2025"] = out["median_equiv_disp_income"] * k
    return out.drop(columns=["cpi_avg"]), [_p(old), _p(new), _p(na)]


def housing() -> tuple[pd.DataFrame, list[dict]]:
    """House prices and rents. Price levels: CSO market-based purchases (2010+) back-cast to 2005
    with the RPPI (flagged `price_estimated`). Rents: RTB average monthly rent, Dublin and the
    UNWEIGHTED mean of the other 25 counties (no national figure is published by tenancy count)."""
    rppi = cso.load("HPA06")
    r = rppi[(rppi["Type of Residential Property"] == "National - all residential properties") & (rppi["Statistic"] == "Residential Property Price Index")]
    rppi_s = r.assign(year=r["Year"].astype(int)).set_index("year")["value"].rename("rppi_national")

    hp = cso.load("HPM03")
    base = hp[
        (hp["Dwelling Status"] == "All Dwelling Statuses")
        & (hp["Stamp Duty Event"] == "Executions")
        & (hp["RPPI Region"] == "All")
        & (hp["Statistic"] == "Median Price")
    ].assign(year=lambda d: pd.to_datetime(d["Month"], format="%Y %B").dt.year)
    g = base.groupby(["Type of Buyer", "year"])["value"].agg(["mean", "count"]).reset_index()
    g = g[g["count"] == 12]
    allb = g[g["Type of Buyer"] == "All Buyer Types"].set_index("year")["mean"].rename("median_price_all")
    ftb = g[g["Type of Buyer"] == "Household Buyer - First-Time Buyer Owner-Occupier"].set_index("year")["mean"].rename("median_price_ftb")

    out = pd.concat([rppi_s, allb, ftb], axis=1).sort_index()
    out["price_estimated"] = False
    first = allb.index.min()
    for yr in out.index[out.index < first]:
        out.loc[yr, "median_price_all"] = allb.iloc[0] * out.loc[yr, "rppi_national"] / out.loc[first, "rppi_national"]
        out.loc[yr, "price_estimated"] = True

    rt = cso.load("RIA02")
    rt = rt[(rt["Property Type"] == "All property types") & (rt["Number of Bedrooms"] == "All bedrooms") & rt["Location"].isin(COUNTIES)]
    rt = rt.assign(year=rt["Year"].astype(int))
    dub = rt[rt["Location"] == "Dublin"].set_index("year")["value"].rename("rent_dublin_monthly")
    rest = rt[rt["Location"] != "Dublin"].groupby("year")["value"].mean().rename("rent_other_counties_mean_monthly")
    out = out.join(dub, how="outer").join(rest, how="outer")
    out.index.name = "year"
    return out.reset_index(), [_p(rppi), _p(hp), _p(rt)]


def build_all() -> dict:
    manifest = {}
    tables = {}
    for name, fn in {
        "cpi_groups": cpi_groups,
        "cpi_detail": cpi_detail,
        "household_income": household_income,
        "housing": housing,
    }.items():
        df, prov = fn()
        df = df[df["year"] >= START].reset_index(drop=True)
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        tables[name] = df
        manifest[name] = {"rows": len(df), "years": [int(df.year.min()), int(df.year.max())], "columns": list(df.columns), "sources": prov}

    e = pd.read_csv(PROCESSED / "earnings.csv")[["year", "avg_weekly_earnings", "survey"]].rename(columns={"survey": "earnings_survey"})
    h = tables["housing"]
    a = e.merge(h, on="year", how="outer").sort_values("year")
    annual_earn = a["avg_weekly_earnings"] * 52
    a["house_price_to_avg_earnings"] = a["median_price_all"] / annual_earn
    a["ftb_price_to_avg_earnings"] = a["median_price_ftb"] / annual_earn
    a["rent_dublin_pct_avg_gross_earnings"] = a["rent_dublin_monthly"] * 12 / annual_earn * 100
    a["rent_other_pct_avg_gross_earnings"] = a["rent_other_counties_mean_monthly"] * 12 / annual_earn * 100
    keep = [
        "year", "earnings_survey", "avg_weekly_earnings", "house_price_to_avg_earnings", "ftb_price_to_avg_earnings",
        "rent_dublin_pct_avg_gross_earnings", "rent_other_pct_avg_gross_earnings", "price_estimated",
    ]
    a = a[keep][a["year"] >= START].reset_index(drop=True)
    a.to_csv(PROCESSED / "affordability.csv", index=False)
    manifest["affordability"] = {"rows": len(a), "years": [int(a.year.min()), int(a.year.max())], "derived_from": ["earnings", "housing", "household_income"]}
    (PROCESSED / "manifest_phase3.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    for k, v in build_all().items():
        print(k, v["rows"], v["years"])
