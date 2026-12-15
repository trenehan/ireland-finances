"""Peer-country comparison (Eurostat): Ireland vs Denmark, Netherlands, Finland, Austria, Germany,
Sweden, the UK (where published) and the EU27, plus "who is at Ireland's 1995 level today"."""
from __future__ import annotations

import json

import pandas as pd

from . import eurostat
from .phase1 import PROCESSED

EU27 = {"Austria","Belgium","Bulgaria","Croatia","Cyprus","Czechia","Denmark","Estonia","Finland","France","Germany","Greece","Hungary","Ireland","Italy","Latvia","Lithuania","Luxembourg","Malta","Netherlands","Poland","Portugal","Romania","Slovakia","Slovenia","Spain","Sweden"}
PEERS = ["IE", "DK", "NL", "FI", "AT", "DE", "SE", "UK", "EU27_2020"]
NAMES = {"IE": "Ireland", "DK": "Denmark", "NL": "Netherlands", "FI": "Finland", "AT": "Austria", "DE": "Germany", "SE": "Sweden", "UK": "United Kingdom", "EU27_2020": "EU27"}


def _p(d):
    return {k: d.attrs.get(k) for k in ("code", "title", "updated", "retrieved")}


def _fetch(code, params, tag):
    d = eurostat.load(code, params, tag=tag)
    d["year"] = d["Time"].astype(int)
    geo = [c for c in d.columns if c.startswith("Geopolitical")][0]
    d["geo_name"] = d[geo]
    return d


def _wide(d, name, geo_codes):
    code_of = {}
    return d.set_index(["geo_name", "year"])["value"].rename(name)


def build() -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    f = {"geo": PEERS}
    hh = _fetch("nama_10_pc", {**f, "na_item": "P31_S14_S15", "unit": "CP_PPS_EU27_2020_HAB"}, "peers")
    inc = _fetch("ilc_di03", {**f, "sex": "T", "age": "TOTAL", "unit": "PPS", "statinfo": "MED_EI"}, "peers")
    pov = _fetch("ilc_li02", {**f, "unit": "PC", "rskpovth": "B_60", "sex": "T", "age": "TOTAL", "statinfo": "MED_EI"}, "peers")
    gini = _fetch("ilc_di12", {**f, "age": "TOTAL"}, "peers")
    hco = _fetch("ilc_lvho07a", {**f, "rskpovth": "TOTAL", "sex": "T", "age": "TOTAL"}, "peers")
    gov = _fetch("gov_10a_main", {**f, "unit": "PC_GDP", "sector": "S13", "na_item": ["TR", "TE"]}, "peers")
    ppp = _fetch("prc_ppp_ind", {**f, "na_item": "PLI_EU27_2020", "ppp_cat": "A01"}, "peers")
    na_col = [c for c in gov.columns if "indicator" in c.lower()][0]
    gr = gov[gov[na_col].str.contains("Total general government revenue|revenue", case=False)]
    ge = gov[gov[na_col].str.contains("Total general government expenditure|expenditure", case=False)]
    parts = [
        _wide(hh, "household_consumption_pps_per_head", PEERS),
        _wide(inc, "median_equiv_income_pps", PEERS),
        _wide(pov, "arop_rate_pct", PEERS),
        _wide(gini, "gini_disposable", PEERS),
        _wide(hco, "housing_cost_overburden_pct", PEERS),
        _wide(gr, "gov_revenue_pct_gdp", PEERS),
        _wide(ge, "gov_expenditure_pct_gdp", PEERS),
        _wide(ppp, "price_level_household_consumption_eu27_100", PEERS),
    ]
    wide = pd.concat(parts, axis=1).reset_index().rename(columns={"geo_name": "country"})

    # who is at Ireland's 1995 level today? (all countries)
    hh_all = _fetch("nama_10_pc", {"na_item": "P31_S14_S15", "unit": "CP_PPS_EU27_2020_HAB"}, "all")
    inc_all = _fetch("ilc_di03", {"sex": "T", "age": "TOTAL", "unit": "PPS", "statinfo": "MED_EI"}, "all")
    return wide, {"hh_all": hh_all, "inc_all": inc_all}, [_p(x) for x in (hh, inc, pov, gini, hco, gov, ppp)]


def level_peers(all_: pd.DataFrame, label: str, latest: int) -> pd.DataFrame:
    """Countries whose latest value is closest to Ireland's 1995 value (and Ireland's own path)."""
    a = all_.set_index(["geo_name", "year"])["value"].unstack("year")
    ie95 = a.loc["Ireland", 1995]
    rows = []
    for c in a.index:
        if pd.notna(a.loc[c, latest]):
            rows.append({"country": c, f"{label}_{latest}": a.loc[c, latest], "ratio_to_ireland_1995": a.loc[c, latest] / ie95})
    return pd.DataFrame(rows).sort_values("ratio_to_ireland_1995"), ie95


def build_all() -> dict:
    wide, alls, prov = build()
    wide.to_csv(PROCESSED / "peers.csv", index=False)
    out = {}
    for key, label, years in (("hh_all", "household_consumption_pps_per_head", range(2025, 2018, -1)), ("inc_all", "median_equiv_income_pps", range(2025, 2018, -1))):
        d = alls[key]
        latest = next(y for y in years if d[(d["year"] == y)]["value"].notna().sum() > 15)
        t, ie95 = level_peers(d, label, latest)
        t.insert(0, "reference_year", latest)
        t["is_eu27_member"] = t["country"].isin(EU27)
        t["ireland_1995_value"] = ie95
        t.to_csv(PROCESSED / f"peers_level_{label}.csv", index=False)
        out[label] = {"latest_year": int(latest), "ireland_1995": float(ie95), "countries": len(t)}
    manifest = {"peers": {"rows": len(wide), "years": [int(wide.year.min()), int(wide.year.max())], "sources": prov}, "level_comparison": out}
    (PROCESSED / "manifest_phase7_peers.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(build_all()["level_comparison"], indent=2))
