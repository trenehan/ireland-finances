"""Phase 4 pipeline: distribution, poverty, wealth and income shares (2003/04+).

Outputs (data/processed): poverty_national, poverty_by_tenure, poverty_by_age, inequality,
earnings_distribution, tax_concentration, factor_shares, wealth + manifest_phase4.json.

Sources: CSO SILC (survey years; 2004-2019 and 2020+ are separate publications), Eurostat EU-SILC
(consistent 2003+ for age, Gini, quintile ratio), CSO administrative earnings (DEA03), Revenue
statistics via CSO (RVA01/RVA06), national accounts (NA014), Household Finance and Consumption Survey.
"""
from __future__ import annotations

import json

import pandas as pd

from . import cso, eurostat
from .phase1 import PROCESSED

TENURES = ["Owner-occupied", "Rented or rent free"]
TOP_BANDS = ["100,000 to 150,000", "150,000 to 200,000", "200,000 to 275,000", "275,000 and over"]


def _p(d: pd.DataFrame) -> dict:
    return {k: d.attrs.get(k) for k in ("code", "title", "updated", "retrieved")}


def _deflator() -> pd.Series:
    cpi = pd.read_csv(PROCESSED / "cpi.csv").set_index("year")["cpi_avg"]
    return cpi.loc[2025] / cpi


def _es(code: str, params: dict) -> pd.DataFrame:
    df = eurostat.load(code, {"geo": "IE", "sinceTimePeriod": 1995, **params})
    df["year"] = df["Time"].astype(int)
    return df


# --- poverty ----------------------------------------------------------------------------------
def poverty_by_tenure() -> tuple[pd.DataFrame, list[dict]]:
    old, new = cso.load("SIA52"), cso.load("SIA66")
    rename = {
        "At Risk of Povery Rate": "arop_rate",
        "At Risk of Poverty Rate": "arop_rate",
        "Consistent Poverty Rate": "consistent_poverty_rate",
        "Enforced Deprivation Rate": "enforced_deprivation_rate",
        "Median Equivalised Nominal Disposable Income": "median_equiv_income_nominal",
        "Median Nominal Household Disposable Income": "median_household_income_nominal",
    }
    parts = []
    for d, series in ((old, "SIA52 (2004-2019)"), (new, "SIA66 (2020+)")):
        x = d[d["Statistic"].isin(rename)].assign(
            stat=lambda t: t["Statistic"].map(rename), year=lambda t: t["Year"].astype(int)
        )
        w = x.pivot_table(index=["year", "Tenure Status"], columns="stat", values="value").reset_index()
        w["silc_series"] = series
        parts.append(w)
    out = pd.concat(parts).rename(columns={"Tenure Status": "tenure"}).sort_values(["tenure", "year"])
    k = _deflator()
    out["median_equiv_income_real_2025"] = out["median_equiv_income_nominal"] * out["year"].map(k)
    out["median_household_income_real_2025"] = out["median_household_income_nominal"] * out["year"].map(k)
    return out.reset_index(drop=True), [_p(old), _p(new)]


def poverty_national(by_tenure: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """National rates. 2020+: CSO directly (SIA60). 2006-2019: population-weighted average of
    the owner/renter rates, using CSO's tenure shares of the population (SIA53) - derived, flagged."""
    new = cso.load("SIA60")
    n = new[new["Sex"] == "Both sexes"]
    m = {
        "At Risk of Poverty Rate": "arop_rate",
        "Consistent Poverty Rate": "consistent_poverty_rate",
        "Enforced Deprivation Rate": "enforced_deprivation_rate",
    }
    a = n[n["Statistic"].isin(m)].assign(stat=lambda t: t["Statistic"].map(m), year=lambda t: t["Year"].astype(int))
    a = a.pivot(index="year", columns="stat", values="value").reset_index()
    a["method"] = "CSO direct (SIA60)"

    prof = cso.load("SIA53")
    share = prof[prof["Statistic"] == "Profile of the Population"].assign(year=lambda t: t["Year"].astype(int))
    share = share.rename(columns={"Tenure Status": "tenure", "value": "pop_share"})[["year", "tenure", "pop_share"]]
    t = by_tenure[by_tenure["year"] <= 2019].merge(share, on=["year", "tenure"])
    rows = []
    for yr, g in t.groupby("year"):
        w = g["pop_share"] / g["pop_share"].sum()
        rows.append(
            {
                "year": yr,
                **{c: (g[c] * w).sum() for c in ["arop_rate", "consistent_poverty_rate", "enforced_deprivation_rate"]},
                "method": "derived: tenure rates weighted by population share (SIA52+SIA53)",
            }
        )
    b = pd.DataFrame(rows)
    eu = _es("ilc_li02", {"unit": "PC", "rskpovth": "B_60", "sex": "T", "statinfo": "MED_EI"})
    return pd.concat([b, a]).sort_values("year").reset_index(drop=True), [_p(new), _p(prof), _p(eu)]


def poverty_by_age() -> tuple[pd.DataFrame, list[dict]]:
    """Eurostat EU-SILC: AROP rate (60% threshold) and median equivalised income (EUR) by age."""
    r = _es("ilc_li02", {"unit": "PC", "rskpovth": "B_60", "sex": "T", "statinfo": "MED_EI"})
    code_col = [c for c in r.columns if c.startswith("Age") or c.lower().startswith("age")][0]
    arop = r.rename(columns={code_col: "age", "value": "arop_rate"})[["year", "age", "arop_rate"]]
    i = _es("ilc_di03", {"unit": "EUR", "sex": "T", "statinfo": "MED_EI"})
    code_col = [c for c in i.columns if c.lower().startswith("age")][0]
    inc = i.rename(columns={code_col: "age", "value": "median_equiv_income_eur"})[["year", "age", "median_equiv_income_eur"]]
    out = arop.merge(inc, on=["year", "age"], how="outer").sort_values(["age", "year"])
    out["median_equiv_income_real_2025"] = out["median_equiv_income_eur"] * out["year"].map(_deflator())
    return out.reset_index(drop=True), [_p(r), _p(i)]


# --- inequality -------------------------------------------------------------------------------
def inequality() -> tuple[pd.DataFrame, list[dict]]:
    g = _es("ilc_di12", {"age": "TOTAL"})
    q = _es("ilc_di11", {"age": "TOTAL", "sex": "T"})
    out = pd.DataFrame(
        {
            "gini_disposable_eurostat": g.set_index("year")["value"],
            "s80_s20_eurostat": q.set_index("year")["value"],
        }
    )
    new = cso.load("SIA75")
    n = new[new["Statistic"].str.startswith("Gini Coefficient (Ratio)")].assign(
        year=lambda t: t["Year"].astype(int),
        stat=lambda t: t["Statistic"].str.extract(r"Equivalised (.*)$")[0].str.lower().str.replace(" ", "_"),
    )
    w = n.pivot(index="year", columns="stat", values="value").add_prefix("gini_").add_suffix("_cso_2020plus")
    out = out.join(w, how="outer")
    out.index.name = "year"
    return out.reset_index(), [_p(g), _p(q), _p(new)]


def earnings_distribution() -> tuple[pd.DataFrame, list[dict]]:
    """Annual earnings of employees (administrative data): percentiles, ratios, real values."""
    d = cso.load("DEA03")
    d = d[d["Sex"] == "Both sexes"].assign(year=lambda t: t["Year"].astype(int))
    d["p"] = d["Percentile"].str.extract(r"(\d+)")[0].astype(int)
    w = d.pivot(index="year", columns="p", values="value")
    out = pd.DataFrame({f"p{p}": w[p] for p in (10, 25, 50, 75, 90, 95)})
    out["p90_p10"] = out["p90"] / out["p10"]
    out["p90_p50"] = out["p90"] / out["p50"]
    out["p50_p10"] = out["p50"] / out["p10"]
    k = _deflator()
    for c in ["p10", "p25", "p50", "p75", "p90", "p95"]:
        out[f"{c}_real_2025"] = out[c] * k.reindex(out.index)
    return out.reset_index(), [_p(d)]


def tax_concentration() -> tuple[pd.DataFrame, list[dict]]:
    """Who pays: income tax by gross-income band (2004-2018) and corporation tax by size (2004-2017)."""
    r = cso.load("RVA01")
    r = r[(r["Type of Gross Income"] == "Gross income") & (r["Marital Status"] == "All Persons")].assign(
        year=lambda t: t["Year"].astype(int)
    )
    tax = r[r["Statistic"].str.contains("Percentage of") & r["Statistic"].str.contains("Tax Deducted")]
    cases = r[r["Statistic"].str.contains("Percentage of") & r["Statistic"].str.contains("Number of Income Cases")]
    top = lambda d: d[d["Range of Gross Income"].isin(TOP_BANDS)].groupby("year")["value"].sum()  # noqa: E731
    out = pd.DataFrame(
        {
            "income_tax_share_paid_by_100k_plus_pct": top(tax),
            "income_tax_cases_share_100k_plus_pct": top(cases),
        }
    )
    tot = r[(r["Statistic"] == "Tax Deducted") & (r["Range of Gross Income"] == "All ranges of income")].set_index("year")["value"]
    out["income_tax_total_eur_m"] = tot
    c = cso.load("RVA06")
    c = c[(c["Type of Incomes or Tax"] == "Tax due") & (c["Statistic"] == "Amount of Corporation Tax")].assign(
        year=lambda t: t["Year"].astype(int)
    )
    rng = c["Range of Net Income"]
    ranges = c[~rng.str.startswith("All")]
    total = ranges.groupby("year")["value"].sum()
    big = ranges[rng[ranges.index].str.contains("Over") | rng[ranges.index].str.contains("5,000,000")]
    huge = ranges[rng[ranges.index].str.contains("Over")]
    total = total.where(total > 0)  # pre-2011 breakdown is not published for "Tax due" (sums to zero)
    out["corp_tax_total_eur_m_sum_of_bands"] = total
    out["corp_tax_share_from_net_income_over_1m_pct"] = big.groupby("year")["value"].sum() / total * 100
    out["corp_tax_share_from_net_income_over_10m_pct"] = huge.groupby("year")["value"].sum() / total * 100
    # Note: bands are '1,000,001 - 5,000,000', '5,000,001 - 10,000,000', 'Over 10,000,000'
    out.index.name = "year"
    return out.reset_index(), [_p(r), _p(c)]


def factor_shares() -> tuple[pd.DataFrame, list[dict]]:
    """Division of net national product at factor cost (NA014), 1995+."""
    d = cso.load("NA014")
    d = d.assign(year=d["Year"].astype(int), n=d["Item"].str.extract(r"^(\d+)")[0].astype(int))
    w = d.pivot(index="year", columns="n", values="value")
    out = pd.DataFrame(index=w.index)
    out["nnp_factor_cost_eur_m"] = w[60]
    out["employee_compensation_eur_m"] = w[45] + w[46] + w[47]
    out["independent_traders_eur_m"] = w[48]
    out["household_property_income_net_eur_m"] = w[49] + w[50] + w[51] + w[52] + w[53]
    out["undistributed_company_profits_eur_m"] = w[55]
    out["government_income_eur_m"] = w[58] - w[57]  # trading/investment income less interest paid on government debt
    out["statistical_discrepancy_eur_m"] = w[59]
    for c in ["employee_compensation", "independent_traders", "household_property_income_net", "undistributed_company_profits", "government_income"]:
        out[f"{c}_share_pct"] = out[f"{c}_eur_m"] / out["nnp_factor_cost_eur_m"] * 100
    out.index.name = "year"
    return out.reset_index(), [_p(d)]


def wealth() -> tuple[pd.DataFrame, list[dict]]:
    """Household Finance and Consumption Survey (2018, 2020, 2023): net wealth by household type and decile."""
    a = cso.load("HFC2037")
    a = a.rename(columns={"Household Composition": "group", "Statistic": "stat", "Year": "year"})
    a["kind"] = "household_composition"
    b = cso.load("HFC2050")
    b = b.rename(columns={"Decile": "group", "Statistic": "stat", "Year": "year"})
    b["kind"] = "net_wealth_decile"
    out = pd.concat([a[["year", "kind", "group", "stat", "value"]], b[["year", "kind", "group", "stat", "value"]]])
    out["year"] = out["year"].astype(int)
    return out.dropna(subset=["value"]).reset_index(drop=True), [_p(a), _p(b)]


def build_all() -> dict:
    manifest = {}
    tenure, prov = poverty_by_tenure()
    jobs = {
        "poverty_by_tenure": (tenure, prov),
        "poverty_national": poverty_national(tenure),
        "poverty_by_age": poverty_by_age(),
        "inequality": inequality(),
        "earnings_distribution": earnings_distribution(),
        "tax_concentration": tax_concentration(),
        "factor_shares": factor_shares(),
        "wealth": wealth(),
    }
    for name, (df, prov) in jobs.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        manifest[name] = {"rows": len(df), "years": [int(df.year.min()), int(df.year.max())], "columns": list(df.columns), "sources": prov}
    (PROCESSED / "manifest_phase4.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    for k, v in build_all().items():
        print(k, v["rows"], v["years"])
