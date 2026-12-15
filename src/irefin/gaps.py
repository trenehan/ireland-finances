"""Gap-filling pipeline: long-run house prices and mortgage rates, ESB-connection supply proxy, NTPF
waiting lists (2014+), and Eurostat net-earnings data used both as a source (2000+) and as an
independent cross-check of the tax engine.

Outputs (data/processed): house_prices_long, mortgage_rates, housing_supply_long, affordability_long,
waiting_lists_monthly, waiting_lists_annual, net_earnings_eurostat, engine_crosscheck + manifest_gaps.json.
Raw downloads: data/raw/ntpf, data/raw/housing (treated as untrusted data; parsed with pandas only).
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import pandas as pd
import requests

from . import cso, eurostat
from . import taxengine as te
from .phase1 import PROCESSED

ROOT = Path(__file__).resolve().parents[2]
RAW_NTPF = ROOT / "data" / "raw" / "ntpf"
RAW_HOUSING = ROOT / "data" / "raw" / "housing"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
ESB_URL = "https://opendata.housing.gov.ie/dataset/eceebb25-071c-4f0e-a293-541e14bc37f1/resource/cbd1927d-12eb-4385-a3a2-d942e280c544/download/esb_connections_by_sector_annually_0.csv"
NTPF_PAGE = "https://www.ntpf.ie/waiting-list-data/open-data/"


def _p(d: pd.DataFrame) -> dict:
    return {k: d.attrs.get(k) for k in ("code", "title", "updated", "retrieved")}


# ------------------------------------------------------------------------------------------------
def house_prices_long() -> tuple[pd.DataFrame, list[dict]]:
    """CSO HSA06 average house prices 1975-2016 (new and second-hand, national and Dublin; based on mortgage
    approvals) used for pre-2005 growth rates, plus the transaction-based median thereafter. The linked
    series is an ESTIMATE flagged by `price_source`."""
    h = cso.load("HSA06")
    h = h.assign(year=h["Year"].astype(int))
    w = h.pivot_table(index="year", columns=["Statistic", "Area"], values="value")
    out = pd.DataFrame(index=w.index)
    out["avg_new_national"] = w[("New House Prices", "National")]
    out["avg_new_dublin"] = w[("New House Prices", "Dublin")]
    out["avg_second_hand_national"] = w[("Second Hand House Prices", "National")]
    out["avg_second_hand_dublin"] = w[("Second Hand House Prices", "Dublin")]
    housing = pd.read_csv(PROCESSED / "housing.csv").set_index("year")
    est = housing["price_estimated"].astype(bool)
    market = housing["median_price_all"].where(~est)  # CSO market-based median, 2010+
    backcast = housing["median_price_all"].where(est)  # RPPI back-cast from 2010 level, 2005-2009
    # HSA06 (mortgage-approval averages) stops tracking the market after 2009 (flat 2010-2016 while the
    # market fell then rose), so it cannot be linked on the 2010-2016 overlap: the ratio to the market
    # median ranges over 0.59-0.81. It is used for GROWTH RATES before 2005 only, anchored to the 2005
    # RPPI-based level, assuming the average-to-median ratio was stable before 2005.
    hs = out["avg_second_hand_national"]
    ratio_overlap = (market.loc[2010:2016] / hs.loc[2010:2016]).dropna()
    out["median_price_linked"] = pd.NA
    out["price_source"] = pd.NA
    anchor = float(backcast.loc[2005] / hs.loc[2005])
    for y in out.index[out.index < 2005]:
        out.loc[y, "median_price_linked"] = hs.loc[y] * anchor
        out.loc[y, "price_source"] = "HSA06 growth, anchored to 2005 RPPI back-cast level"
    for y in backcast.dropna().index:
        out.loc[y, "median_price_linked"] = backcast.loc[y]
        out.loc[y, "price_source"] = "RPPI back-cast from 2010 median (phase 3)"
    for y in market.dropna().index:
        out.loc[y, "median_price_linked"] = market.loc[y]
        out.loc[y, "price_source"] = "CSO market-based median (HPM03)"
    out["median_price_linked"] = out["median_price_linked"].astype(float)
    out["anchor_ratio_2005"] = anchor
    out["overlap_ratio_2010_2016_min"], out["overlap_ratio_2010_2016_max"] = float(ratio_overlap.min()), float(ratio_overlap.max())
    # disagreement between HSA06 and the RPPI-based path 2005-2009 (a measure of how far to trust pre-2005 levels)
    rb = backcast.dropna()
    out["hsa06_vs_rppi_growth_2005_2009"] = float((hs.loc[2009] / hs.loc[2005]) / (rb.loc[2009] / rb.loc[2005]))
    out.index.name = "year"
    return out.loc[1995:].reset_index(), [_p(h)]


def mortgage_rates() -> tuple[pd.DataFrame, list[dict]]:
    f = cso.load("FIM09")
    f = f[f["Interest Rate"] == "Representative Building Societies mortgage rate"].dropna(subset=["value"])
    f = f.assign(year=f["Month"].str[:4].astype(int))
    c = cso.load("CBM02")
    c = c[c["Statistic"].str.startswith("Variable interest rate")].dropna(subset=["value"])
    c = c.assign(year=c["Month"].str[:4].astype(int))
    fa = f.groupby("year")["value"].agg(["mean", "count"])
    ca = c.groupby("year")["value"].agg(["mean", "count"])
    out = pd.DataFrame({"rate_bsoc_pct": fa["mean"], "months_bsoc": fa["count"], "rate_cbi_variable_pct": ca["mean"], "months_cbi": ca["count"]})
    out["mortgage_rate_pct"] = out["rate_bsoc_pct"].where(out["months_bsoc"] == 12)
    full_c = out["months_cbi"] == 12
    out.loc[out["mortgage_rate_pct"].isna() & full_c, "mortgage_rate_pct"] = out.loc[out["mortgage_rate_pct"].isna() & full_c, "rate_cbi_variable_pct"]
    out["rate_source"] = ["Building societies (FIM09)" if m == 12 else ("Central Bank variable (CBM02)" if pd.notna(r) else None) for m, r in zip(out["months_bsoc"].fillna(0), out["mortgage_rate_pct"])]
    out.index.name = "year"
    return out.loc[1995:].reset_index(), [_p(f), _p(c)]


def mne_gva() -> tuple[pd.DataFrame, list[dict]]:
    """Gross value added (current prices, EUR million) of the CSO's 'foreign-owned multinational enterprise dominated'
    sectors versus all other sectors, annual sums of complete years (CSO NAQ06)."""
    d = cso.load("NAQ06")
    x = d[d["Statistic"] == "GVA at Current Basic Prices"].copy()
    x["year"] = x["Quarter"].str[:4].astype(int)
    g = x.groupby(["Sector", "year"])["value"].agg(["sum", "count"])
    g = g[g["count"] == 4]["sum"].unstack(0)
    out = pd.DataFrame(
        {
            "gva_all_sectors": g["All sectors"],
            "gva_mne_dominated_sectors": g["Foreign-owned multinational enterprise dominated"],
            "gva_other_sectors": g[[c for c in g.columns if c.startswith("Other sectors")][0]],
        }
    )
    out["mne_dominated_share_pct"] = out["gva_mne_dominated_sectors"] / out["gva_all_sectors"] * 100
    out.index.name = "year"
    return out.loc[1995:].reset_index(), [_p(d)]


def housing_supply_long() -> tuple[pd.DataFrame, list[dict]]:
    RAW_HOUSING.mkdir(parents=True, exist_ok=True)
    path = RAW_HOUSING / "esb_connections_by_sector_annually.csv"
    if not path.exists():
        r = requests.get(ESB_URL, headers=UA, timeout=120)
        r.raise_for_status()
        path.write_bytes(r.content)
    d = pd.read_csv(path, encoding="utf-8-sig", thousands=",", skiprows=1)  # first line is a title row
    d.columns = [re.sub(r"\s+", " ", str(c)).strip() for c in d.columns]
    d = d.rename(columns={d.columns[0]: "year"})
    d = d[pd.to_numeric(d["year"], errors="coerce").notna()].copy()
    d["year"] = d["year"].astype(int)
    for c in d.columns[1:]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.rename(columns={"Total": "esb_connections_total", "Private Houses": "esb_connections_private"})
    base = pd.read_csv(PROCESSED / "housing_capacity.csv").set_index("year")[["population_thousands", "new_dwelling_completions", "net_migration_thousands"]]
    out = base.join(d.set_index("year")[["esb_connections_total", "esb_connections_private"]], how="outer")
    out["population_thousands"] = pd.read_csv(PROCESSED / "population_migration.csv").set_index("year")["population_thousands"].reindex(out.index)
    out["persons_added_per_esb_connection"] = out["population_thousands"].diff() * 1000 / out["esb_connections_total"]
    out["esb_over_cso_completions"] = out["esb_connections_total"] / out["new_dwelling_completions"]
    out.index.name = "year"
    return out.loc[1995:2025].reset_index(), [{"code": "ESB connections (Dept of Housing)", "title": ESB_URL, "updated": None, "retrieved": time.strftime("%Y-%m-%d")}]


def affordability_long() -> pd.DataFrame:
    hp = pd.read_csv(PROCESSED / "house_prices_long.csv").set_index("year")
    mr = pd.read_csv(PROCESSED / "mortgage_rates.csv").set_index("year")
    e = pd.read_csv(PROCESSED / "earnings.csv").set_index("year")
    out = pd.DataFrame(index=hp.index)
    out["median_price_linked"] = hp["median_price_linked"]
    out["price_source"] = hp["price_source"]
    out["avg_annual_earnings"] = e["avg_weekly_earnings"] * 52
    out["earnings_survey"] = e["survey"]
    out["compensation_per_employee"] = e["compensation_per_employee_eur"]
    out["price_to_avg_earnings"] = out["median_price_linked"] / out["avg_annual_earnings"]
    out["price_to_compensation_per_employee"] = out["median_price_linked"] / out["compensation_per_employee"]
    out["mortgage_rate_pct"] = mr["mortgage_rate_pct"]
    r = out["mortgage_rate_pct"] / 100 / 12
    n = 30 * 12
    loan = 0.9 * out["median_price_linked"]
    out["monthly_payment_90ltv_30y"] = loan * r / (1 - (1 + r) ** (-n))
    out["payment_pct_of_avg_gross_earnings"] = out["monthly_payment_90ltv_30y"] * 12 / out["avg_annual_earnings"] * 100
    out["payment_pct_of_compensation"] = out["monthly_payment_90ltv_30y"] * 12 / out["compensation_per_employee"] * 100
    return out.loc[1996:].reset_index()


# ---- waiting lists --------------------------------------------------------------------------------
def _ntpf_files() -> list[Path]:
    RAW_NTPF.mkdir(parents=True, exist_ok=True)
    have = list(RAW_NTPF.glob("*.csv"))
    if have:
        return sorted(have)
    page = requests.get(NTPF_PAGE, headers=UA, timeout=60).text
    links = sorted(set(re.findall(r'https://www\.ntpf\.ie/app/uploads/[^"\'\s]+\.csv', page)))
    want = [x for x in links if re.search(r"(IPDC|OP)-Waiting-List-[Bb]y-Group-Hospital-\d{4}|OpenData_(IPDC|OP)National01_\d{4}", x)]
    for u in want:
        p = RAW_NTPF / Path(u).name
        r = requests.get(u, headers=UA, timeout=180)
        r.raise_for_status()
        p.write_bytes(r.content)
        time.sleep(0.4)
    return sorted(RAW_NTPF.glob("*.csv"))


def _lower_bound(band: str) -> int:
    return int(re.match(r"\s*(\d+)", band).group(1))


def _read_ntpf(p: Path) -> pd.DataFrame | None:
    kind = "IPDC" if "IPDC" in p.name else "OP"
    d = pd.read_csv(p, encoding="utf-8-sig", thousands=",", low_memory=False)
    d.columns = [str(c).strip() for c in d.columns]
    if "ArchiveDate" in d.columns:  # new layout, one column per time band
        d = d.rename(columns={"ArchiveDate": "date"})
        cols = ["0-6 Months", "6-12 Months", "12-18 Months", "18 Months +"]
        d["date"] = pd.to_datetime(d["date"], dayfirst=True, errors="coerce")
        g = d.groupby("date")[cols].sum()
        g["total"] = g.sum(axis=1)
        g["over_12m"] = g["12-18 Months"] + g["18 Months +"]
        g["over_18m"] = g["18 Months +"]
        layout = "new"
    else:  # old layout, one row per hospital/specialty/case/age/time band
        dc = d.columns[0]
        tb = [c for c in d.columns if c.lower().startswith("time")][0]
        tot = [c for c in d.columns if c in ("Count", "Total")][0]
        d = d[d[tb].notna() & d[dc].notna()].copy()  # drop blank/footer rows
        d[tot] = pd.to_numeric(d[tot], errors="coerce")
        d["date"] = pd.to_datetime(d[dc], dayfirst=("/" in str(d[dc].iloc[0])), errors="coerce")
        d["lb"] = d[tb].astype(str).map(_lower_bound)
        g = pd.DataFrame(
            {
                "total": d.groupby("date")[tot].sum(),
                "over_12m": d[d["lb"] >= 12].groupby("date")[tot].sum(),
                "over_18m": d[d["lb"] >= 18].groupby("date")[tot].sum(),
            }
        ).fillna(0)
        layout = "old"
    g = g[["total", "over_12m", "over_18m"]].reset_index()
    g["list"], g["layout"], g["file"] = kind, layout, p.name
    return g.dropna(subset=["date"])


def waiting_lists() -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    parts = [x for x in (_read_ntpf(p) for p in _ntpf_files()) if x is not None]
    m = pd.concat(parts)
    # where an old and a new file cover the same list and date, prefer the new layout
    m = m.sort_values(["list", "date", "layout"]).drop_duplicates(["list", "date"], keep="first")
    m = m.sort_values(["list", "date"]).reset_index(drop=True)
    m["year"] = m["date"].dt.year
    m["pct_over_12m"] = m["over_12m"] / m["total"] * 100
    m["pct_over_18m"] = m["over_18m"] / m["total"] * 100
    last = m.sort_values("date").groupby(["list", "year"]).tail(1).copy()
    pop = pd.read_csv(PROCESSED / "population_migration.csv").set_index("year")["population_thousands"]
    last["per_1000_population"] = last["total"] / last["year"].map(pop)
    last = last.rename(columns={"date": "latest_snapshot"})[["list", "year", "latest_snapshot", "total", "over_12m", "over_18m", "pct_over_12m", "pct_over_18m", "per_1000_population"]]
    return m.drop(columns=["file"]), last.reset_index(drop=True), [{"code": "NTPF open data", "title": NTPF_PAGE, "updated": None, "retrieved": time.strftime("%Y-%m-%d")}]


# ---- Eurostat net earnings ------------------------------------------------------------------------
def net_earnings() -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    d = eurostat.load("earn_nt_net", {"geo": "IE", "currency": "EUR"}, tag="IE_EUR")
    d["year"] = d["Time"].astype(int)
    ecase = [c for c in d.columns if c.lower().startswith("household") or "ecase" in c.lower() or c.lower().startswith("single") or "case" in c.lower()]
    est = [c for c in d.columns if c.lower().startswith("structure") or "estruct" in c.lower() or "earning" in c.lower() and "Time" not in c][0]
    return d, est, [_p(d)]


def build_net_earnings() -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    d = eurostat.load("earn_nt_net", {"geo": "IE", "currency": "EUR"}, tag="IE_EUR")
    d["year"] = d["Time"].astype(int)
    cols = d.columns.tolist()
    case_col = [c for c in cols if c not in ("Time", "value", "year") and d[c].astype(str).str.contains("Single person without children earning 100%").any()][0]
    struct_col = [c for c in cols if c not in ("Time", "value", "year", case_col) and d[c].astype(str).str.contains("Net earning").any()][0]
    short = {"Gross earning": "gross", "Taxes": "tax", "Social Security": "social_security", "Net earning": "net", "Family allowances": "family_allowances"}
    case_map = {
        "Single person without children earning 50% of the average earning": "P1_AW50", "Single person without children earning 67% of the average earning": "P1_AW67",
        "Single person without children earning 100% of the average earning": "P1_AW100", "Single person without children earning 125% of the average earning": "P1_AW125",
        "Single person without children earning 167% of the average earning": "P1_AW167",
    }
    x = d[d[case_col].isin(case_map) & d[struct_col].isin(short)].copy()
    x["case"], x["item"] = x[case_col].map(case_map), x[struct_col].map(short)
    wide = x.pivot_table(index=["case", "year"], columns="item", values="value").reset_index()
    wide["tax_pct_of_gross"] = wide["tax"] / wide["gross"] * 100
    wide["social_security_pct_of_gross"] = wide["social_security"] / wide["gross"] * 100
    wide["total_deduction_pct_of_gross"] = (wide["tax"] + wide["social_security"]) / wide["gross"] * 100
    # cross-check of the engine, 2001+ complete years, single person without children (2012+ is independent;
    # 2001-2011 levies and PRSI were derived from this same data, so there it is a consistency check)
    rules = te.load_rules()
    rows = []
    for _, r in wide[wide["year"].between(2001, 2025)].iterrows():
        t = te.compute(float(r["gross"]), int(r["year"]), rules)
        rows.append({"case": r["case"], "year": int(r["year"]), "gross": r["gross"], "eurostat_net": r["net"], "engine_net": t.net,
                     "diff_pct_of_gross": (t.net - r["net"]) / r["gross"] * 100,
                     "eurostat_tax_plus_ss": r["tax"] + r["social_security"], "engine_tax_plus_ss": t.total_direct,
                     # deductions are the like-for-like comparison: Eurostat's 2024-2025 NET exceeds gross at 50% of
                     # average earnings, so its net figure there includes something other than tax and PRSI
                     "deduction_diff_eur": t.total_direct - (r["tax"] + r["social_security"]),
                     "deduction_diff_pct_of_gross": (t.total_direct - (r["tax"] + r["social_security"])) / r["gross"] * 100})
    return wide, pd.DataFrame(rows), [_p(d)]


def build_all() -> dict:
    manifest = {}
    for name, fn in {"house_prices_long": house_prices_long, "mortgage_rates": mortgage_rates, "housing_supply_long": housing_supply_long, "mne_gva": mne_gva}.items():
        df, prov = fn()
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        manifest[name] = {"rows": len(df), "years": [int(df.year.min()), int(df.year.max())], "sources": prov}
    a = affordability_long()
    a.to_csv(PROCESSED / "affordability_long.csv", index=False)
    manifest["affordability_long"] = {"rows": len(a), "years": [int(a.year.min()), int(a.year.max())]}
    m, last, prov = waiting_lists()
    m.to_csv(PROCESSED / "waiting_lists_monthly.csv", index=False)
    last.to_csv(PROCESSED / "waiting_lists_annual.csv", index=False)
    manifest["waiting_lists"] = {"monthly_rows": len(m), "annual_rows": len(last), "years": [int(m.year.min()), int(m.year.max())], "sources": prov}
    w, x, prov = build_net_earnings()
    w.to_csv(PROCESSED / "net_earnings_eurostat.csv", index=False)
    x.to_csv(PROCESSED / "engine_crosscheck.csv", index=False)
    manifest["net_earnings_eurostat"] = {"rows": len(w), "years": [int(w.year.min()), int(w.year.max())], "sources": prov}
    manifest["engine_crosscheck"] = {"rows": len(x)}
    (PROCESSED / "manifest_gaps.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "sources"} for k, v in build_all().items()}, indent=2))
