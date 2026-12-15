"""Phase 5 pipeline: population and capacity, and spending paired with outcomes (1995+).

Outputs (data/processed): population_structure, housing_capacity, health_capacity,
education_outcomes, social_protection_outcomes, spending_vs_outcomes (tidy long) + manifest_phase5.json.

Principle: this phase pairs each spending line with a result. It reports what moved, not why.
"""
from __future__ import annotations

import json

import pandas as pd

from . import cso, eurostat
from .phase1 import PROCESSED


def _p(d: pd.DataFrame) -> dict:
    return {k: d.attrs.get(k) for k in ("code", "title", "updated", "retrieved")}


def _es(code: str, params: dict) -> pd.DataFrame:
    df = eurostat.load(code, {"geo": "IE", **params})
    df["year"] = df["Time"].astype(int)
    return df


def _series(df: pd.DataFrame, name: str) -> pd.Series:
    s = df.groupby("year")["value"].first()
    return s.rename(name)


def _base() -> pd.DataFrame:
    pop = pd.read_csv(PROCESSED / "population_migration.csv")
    cpi = pd.read_csv(PROCESSED / "cpi.csv")[["year", "cpi_avg"]]
    b = pop.merge(cpi, on="year", how="left")
    b["deflator_to_2025"] = b["cpi_avg"].iloc[b.index[b.year == 2025][0]] / b["cpi_avg"]
    return b.set_index("year")


def _cofog_real_per_head(code: str) -> pd.Series:
    c = pd.read_csv(PROCESSED / "cofog.csv")
    s = c[c["code"] == code].set_index("year")["eur_m"]
    b = _base()
    return (s * b["deflator_to_2025"] / b["population_thousands"] * 1000).dropna()


# ------------------------------------------------------------------------------------------------
def population_structure() -> tuple[pd.DataFrame, list[dict]]:
    pop = cso.load("PEA01")
    p = pop[pop["Sex"] == "Both sexes"].assign(year=lambda d: d["Year"].astype(int))
    w = p.pivot(index="year", columns="Age Group", values="value")
    out = pd.DataFrame(index=w.index)
    out["population_thousands"] = w["All ages"]
    out["age_0_14_thousands"] = w["0 - 14 years"]
    out["age_65_plus_thousands"] = w["65 years and over"] if "65 years and over" in w else pd.NA
    out["age_65_plus_pct"] = out["age_65_plus_thousands"] / out["population_thousands"] * 100
    out["age_0_14_pct"] = out["age_0_14_thousands"] / out["population_thousands"] * 100
    out["population_growth_pct"] = out["population_thousands"].pct_change() * 100

    emp = cso.load("NAQ09")
    e = emp[(emp["Statistic"] == "Persons in Employment") & (emp["NACE Rev. 2 Sector"] == "All Sectors") & (emp["Employment Status"] == "All persons in employment")].copy()
    e["year"] = e["Quarter"].str[:4].astype(int)
    g = e.groupby("year")["value"].agg(["mean", "count"])
    out["employment_thousands"] = g[g["count"] == 4]["mean"]
    out["employed_per_100_population"] = out["employment_thousands"] / out["population_thousands"] * 100

    old = cso.load("LRA03")
    o = old.assign(year=old["Year"].astype(int)).set_index("year")["value"]
    u = _es("une_rt_a", {"age": "Y15-74", "unit": "PC_ACT", "sex": "T"})
    new = _series(u, "unemployment_rate_pct")
    # CSO standardised rate to 2014, Eurostat afterwards (Eurostat has no Irish values for 2003-2012;
    # the two differ by ~0.5-0.7pp where they overlap, so the source is flagged per row).
    out["unemployment_rate_pct"] = o.reindex(out.index)
    fill = new[new.index > 2014]
    out.loc[fill.index.intersection(out.index), "unemployment_rate_pct"] = fill
    out["unemployment_source"] = ["CSO LRA03 (SUR)" if y <= 2014 else "Eurostat une_rt_a" for y in out.index]
    return out.sort_index().loc[1995:].reset_index(), [_p(pop), _p(emp), _p(old), _p(u)]


def housing_capacity() -> tuple[pd.DataFrame, list[dict]]:
    """Census housing stock (1991-2022), plus completions (2012+) and net migration per year."""
    old = cso.load("CD464")
    o = old[(old["Province County or City"] == "State") & (old["Statistic"] == "Total housing stock")]
    stock = pd.DataFrame({"year": o["CensusYear"].astype(int), "housing_stock": o["value"].values})
    vac = old[(old["Province County or City"] == "State") & (old["Statistic"] == "Vacant")]
    stock["vacant_dwellings"] = vac["value"].values
    new = cso.load("FP008")
    n = new[new["County"] == "Ireland"]
    add = []
    for yr, stat_stock, stat_vac in ((2016, "Housing Stock - 2016", "Vacant Dwellings 2016"), (2022, "Housing Stock -2022", "Vacant Dwellings 2022")):
        a = n[n["Statistic"] == stat_stock]["value"]
        v = n[n["Statistic"] == stat_vac]["value"]
        if len(a):
            add.append({"year": yr, "housing_stock": float(a.iloc[0]), "vacant_dwellings": float(v.iloc[0]) if len(v) else None})
    stock = pd.concat([stock, pd.DataFrame(add)]).drop_duplicates("year").sort_values("year")
    stock["is_census_year"] = True

    comp = cso.load("NDA01")
    c = comp[comp["Eircode Output"] == "All"].assign(year=lambda d: d["Year"].astype(int)).set_index("year")["value"].rename("new_dwelling_completions")

    b = _base()[["population_thousands", "net_migration_thousands", "immigrants_thousands"]]
    out = b.join(stock.set_index("year")).join(c)
    out["is_census_year"] = out["is_census_year"].fillna(False).astype(bool)
    out["persons_per_dwelling_census"] = out["population_thousands"] * 1000 / out["housing_stock"]
    out["net_migration_per_completion"] = out["net_migration_thousands"] * 1000 / out["new_dwelling_completions"]
    out["pop_change_per_completion"] = out["population_thousands"].diff() * 1000 / out["new_dwelling_completions"]
    out["housing_spend_real_per_head"] = _cofog_real_per_head("GF06")
    out["housing_benefit_real_per_head"] = _cofog_real_per_head("GF1006")
    return out.loc[1995:].reset_index(), [_p(old), _p(new), _p(comp)]


def health_capacity() -> tuple[pd.DataFrame, list[dict]]:
    # Acute (curative) beds are used because total beds changed definition between the two Eurostat
    # tables (485 -> 283 per 100k in 2008/09); acute beds are identical in both over 2009-2015.
    beds_hist = _es("hlth_rs_bds", {"unit": "P_HTHAB", "facility": "HBEDT_CUR"})  # 1960-2019
    beds_new = _es("hlth_rs_bds1", {"unit": "P_HTHAB", "facility": "HBEDT_CUR", "hlthcare": "TOTAL"})  # 2009+
    bh, bn = _series(beds_hist, "x").dropna(), _series(beds_new, "x").dropna()
    beds_s = pd.concat([bh[bh.index < 2009], bn[bn.index >= 2009]]).sort_index().rename("acute_hospital_beds_per_100k")
    docs = _es("hlth_rs_prs1", {"unit": "P_HTHAB", "wstatus": "PRACT", "isco08": "OC221"})
    le = _es("demo_mlexpec", {"sex": "T", "age": "Y_LT1"})
    unmet = _es("hlth_silc_08", {"reason": ["TXP", "WLIST"], "age": "Y_GE16", "sex": "T", "quant_inc": "TOTAL"})
    code_col = [c for c in unmet.columns if "reason" in c.lower()][0]
    um = unmet.pivot_table(index="year", columns=code_col, values="value")
    um.columns = ["unmet_need_" + ("cost" if "expens" in c.lower() else "waiting_list" if "wait" in c.lower() else c)[:40] + "_pct" for c in um.columns]
    out = pd.concat(
        [
            beds_s,
            _series(docs, "doctors_per_100k"),
            _series(le, "life_expectancy_at_birth"),
            um,
        ],
        axis=1,
    )
    out["health_spend_real_per_head"] = _cofog_real_per_head("GF07")
    ps = pd.read_csv(PROCESSED / "population_structure.csv").set_index("year") if (PROCESSED / "population_structure.csv").exists() else None
    if ps is not None:
        out["age_65_plus_pct"] = ps["age_65_plus_pct"]
    out.index.name = "year"
    return out.sort_index().loc[1995:].reset_index(), [_p(beds_hist), _p(beds_new), _p(docs), _p(le), _p(unmet)]


def education_outcomes() -> tuple[pd.DataFrame, list[dict]]:
    prim = cso.load("EDA57")
    p = prim[
        (prim["County"] == "All Counties")
        & (prim["School Programme"] == "All first level school programmes")
        & (prim["Statistic"] == "Pupils in National Schools")
    ]
    p = p.assign(year=lambda d: d["Academic Year"].str[:4].astype(int)).set_index("year")["value"].rename("primary_pupils")
    cl = prim[
        (prim["County"] == "All Counties")
        & (prim["School Programme"] == "All first level school programmes")
        & (prim["Statistic"] == "Classes in National Schools")
    ]
    cl = cl.assign(year=lambda d: d["Academic Year"].str[:4].astype(int)).set_index("year")["value"].rename("primary_classes")
    sec = cso.load("EDA70")
    s = sec[
        (sec["Sex"] == "Both sexes")
        & (sec["School Programme"] == "All second level school programmes")
        & (sec["Type of School"] == "Second level education institutions aided by the Department of Education")
    ]
    if s.empty:
        s = sec[(sec["Sex"] == "Both sexes") & (sec["School Programme"] == "All second level school programmes")].groupby("Academic Year", as_index=False)["value"].sum()
        s = s.assign(year=lambda d: d["Academic Year"].str[:4].astype(int)).set_index("year")["value"]
    else:
        s = s.assign(year=lambda d: d["Academic Year"].str[:4].astype(int)).set_index("year")["value"]
    s = s.rename("second_level_pupils")
    el = _es("edat_lfse_14", {"sex": "T", "wstatus": "POP"})
    ter = _es("edat_lfse_03", {"sex": "T", "age": "Y25-34", "isced11": "ED5-8"})
    out = pd.concat([p, cl, s, _series(el, "early_school_leavers_pct"), _series(ter, "tertiary_attainment_25_34_pct")], axis=1)
    out["pupils_per_class_primary"] = out["primary_pupils"] / out["primary_classes"]
    pop = pd.read_csv(PROCESSED / "population_structure.csv").set_index("year")
    out["education_spend_real_per_head"] = _cofog_real_per_head("GF09")
    out["education_spend_real_per_pupil_1st_2nd_level_incl_tertiary"] = (
        out["education_spend_real_per_head"] * pop["population_thousands"] * 1000 / (out["primary_pupils"] + out["second_level_pupils"])
    )
    out.index.name = "year"
    return out.sort_index().loc[1995:].reset_index(), [_p(prim), _p(sec), _p(el), _p(ter)]


def social_protection_outcomes() -> tuple[pd.DataFrame, list[dict]]:
    before = _es("ilc_li10", {"statinfo": "MED_EI", "rskpovth": "B_60", "sex": "T", "age": "TOTAL"})
    after = _es("ilc_li02", {"unit": "PC", "rskpovth": "B_60", "sex": "T", "age": "TOTAL", "statinfo": "MED_EI"})
    out = pd.concat([_series(before, "arop_before_transfers_pct"), _series(after, "arop_after_transfers_pct")], axis=1)
    out["poverty_reduction_pp"] = out["arop_before_transfers_pct"] - out["arop_after_transfers_pct"]
    out["social_protection_spend_real_per_head"] = _cofog_real_per_head("GF10")
    inv = _es("gov_10a_main", {"sector": "S13", "unit": "MIO_EUR", "na_item": "P51G"})
    b = _base()
    out["gov_investment_real_per_head"] = _series(inv, "x") * b["deflator_to_2025"] / b["population_thousands"] * 1000
    out.index.name = "year"
    return out.sort_index().loc[1995:].reset_index(), [_p(before), _p(after), _p(inv)]


def spending_vs_outcomes(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Tidy long table: domain, year, measure, kind (spend | capacity | outcome), value."""
    spec = {
        "health": ("health_capacity", {"health_spend_real_per_head": "spend", "acute_hospital_beds_per_100k": "capacity", "doctors_per_100k": "capacity", "life_expectancy_at_birth": "outcome"}),
        "education": ("education_outcomes", {"education_spend_real_per_head": "spend", "pupils_per_class_primary": "capacity", "early_school_leavers_pct": "outcome", "tertiary_attainment_25_34_pct": "outcome"}),
        "housing": ("housing_capacity", {"housing_spend_real_per_head": "spend", "housing_benefit_real_per_head": "spend", "new_dwelling_completions": "capacity", "persons_per_dwelling_census": "outcome"}),
        "social_protection": ("social_protection_outcomes", {"social_protection_spend_real_per_head": "spend", "arop_before_transfers_pct": "outcome", "arop_after_transfers_pct": "outcome", "poverty_reduction_pp": "outcome"}),
    }
    rows = []
    for dom, (tbl, cols) in spec.items():
        t = tables[tbl]
        for col, kind in cols.items():
            x = t[["year", col]].dropna().rename(columns={col: "value"})
            x["domain"], x["measure"], x["kind"] = dom, col, kind
            rows.append(x)
    return pd.concat(rows)[["domain", "kind", "measure", "year", "value"]].reset_index(drop=True)


def build_all() -> dict:
    manifest, tables = {}, {}
    # population_structure first: others read it
    for name, fn in {
        "population_structure": population_structure,
        "housing_capacity": housing_capacity,
        "health_capacity": health_capacity,
        "education_outcomes": education_outcomes,
        "social_protection_outcomes": social_protection_outcomes,
    }.items():
        df, prov = fn()
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        tables[name] = df
        manifest[name] = {"rows": len(df), "years": [int(df.year.min()), int(df.year.max())], "columns": list(df.columns), "sources": prov}
    s = spending_vs_outcomes(tables)
    s.to_csv(PROCESSED / "spending_vs_outcomes.csv", index=False)
    manifest["spending_vs_outcomes"] = {"rows": len(s), "years": [int(s.year.min()), int(s.year.max())], "derived_from": list(tables)}
    (PROCESSED / "manifest_phase5.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    for k, v in build_all().items():
        print(k, v["rows"], v["years"])
