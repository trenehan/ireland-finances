"""Build report/index.html: a self-contained static page generated from data/processed/*.csv.

No numbers are typed into the page: every figure comes from the processed tables (and the verdicts
from scorecard.csv). Charts use Chart.js from cdnjs (pinned).
"""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

from . import chart_notes, conclusions
from .phase1 import PROCESSED

ROOT_DIR = Path(__file__).resolve().parents[2]
REPORT = ROOT_DIR / "docs"


def _r(n: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED / f"{n}.csv")


def _series(df: pd.DataFrame, x: str, y: str) -> list:
    d = df[[x, y]].dropna()
    return [[int(a), round(float(b), 3)] for a, b in zip(d[x], d[y])]


# Plainer names for COFOG level-2 lines; anything not listed keeps its Eurostat name.
COFOG_PLAIN = {
    "GF0101": "Government departments, Revenue, foreign affairs", "GF0102": "Overseas aid", "GF0103": "General government services",
    "GF0106": "Other public services", "GF0107": "Interest on the national debt",
    "GF0201": "Defence Forces", "GF0203": "Military aid abroad", "GF0205": "Other defence",
    "GF0301": "Garda\u00ed", "GF0302": "Fire services", "GF0303": "Courts", "GF0306": "Other safety and justice",
    "GF0401": "Business, jobs and general economic support", "GF0402": "Farming, forestry and fishing", "GF0403": "Energy",
    "GF0404": "Manufacturing, construction and mining", "GF0405": "Roads and public transport", "GF0406": "Communications", "GF0409": "Other economic spending",
    "GF0502": "Sewage and waste water", "GF0503": "Pollution reduction", "GF0504": "Nature and landscape", "GF0506": "Other environmental",
    "GF0606": "Other housing and community",
    "GF0701": "Medicines and medical equipment", "GF0702": "GPs, clinics and other outpatient care", "GF0703": "Hospitals", "GF0704": "Public health", "GF0706": "Other health, including administration",
    "GF0801": "Sport and recreation", "GF0802": "Arts and culture", "GF0803": "Broadcasting (incl. RT\u00c9)", "GF0804": "Religious and community services", "GF0806": "Other culture and recreation",
    "GF0901": "Primary schools and pre-school", "GF0902": "Secondary schools", "GF0903": "Further education and training", "GF0904": "Universities and colleges",
    "GF0905": "Education not tied to a level", "GF0906": "School transport, meals and other services", "GF0908": "Other education",
    "GF1001": "Sickness and disability", "GF1002": "Pensions and supports for older people", "GF1003": "Widows', widowers' and survivors' pensions",
    "GF1004": "Family and children", "GF1005": "Unemployment", "GF1006": "Housing supports (e.g. HAP)", "GF1007": "Poverty, homelessness, refugees and similar", "GF1009": "Other, including administration",
}


def flow_breakdowns(functions: list[str], shares_year: dict[int, int]) -> list[dict]:
    """For each spending area, its sub-areas as % of that area, per diagram year (COFOG level 2)."""
    c = _r("cofog").dropna(subset=["eur_m"])
    code_of = {r["name"]: r["code"] for _, r in c[c["code"].str.len() == 4].drop_duplicates("code").iterrows()}
    names = c.drop_duplicates("code").set_index("code")["name"]
    wide = c.pivot(index="year", columns="code", values="eur_m")
    out = []
    for f in functions:
        parent = code_of[f]
        kids = [k_ for k_ in wide.columns if len(k_) == 6 and k_.startswith(parent) and wide[k_].abs().sum() > 0]
        kids.sort(key=lambda k_: -wide[k_].iloc[-1])
        label = lambda k_: COFOG_PLAIN.get(k_, "Research" if names[k_].startswith("R&D") else names[k_])
        out.append({
            "names": [label(k_) for k_ in kids],
            "shares": {int(y): [round(float(wide.loc[u, k_] / wide.loc[u, parent] * 100), 2) for k_ in kids] for y, u in shares_year.items()},
        })
    return out


def build_data() -> dict:
    na, pop, cpi = _r("national_accounts").set_index("year"), _r("population_migration").set_index("year"), _r("cpi").set_index("year")["cpi_avg"]
    hh, gov, taxc = _r("household_income").set_index("year"), _r("gov_summary").set_index("year"), _r("tax_composition").set_index("year")
    acc = _r("gov_accounts").set_index("year")
    pa = _r("poverty_by_age"); pa = pa[pa["age"] == "Total"].set_index("year")
    k = cpi.loc[2025] / cpi
    idx = lambda s: (s / s.loc[1995] * 100).dropna()  # noqa: E731
    gdp_pc = na["gdp"] / pop["population_thousands"] * k
    gni_pc = na["gni_star"] / pop["population_thousands"] * k
    cons = hh["personal_consumption_per_head_real_2025"]
    med = pa["median_equiv_income_real_2025"]
    series_1 = {
        "GDP per head": idx(gdp_pc), "GNI* per head": idx(gni_pc), "Personal consumption per head": idx(cons), "Median equivalised income": idx(med),
    }
    d = {"index_1995": {n: [[int(y), round(float(v), 1)] for y, v in s.items()] for n, s in series_1.items()}}
    g = {"GDP per head": gdp_pc, "GNI* per head": gni_pc, "Personal consumption per head": cons}
    chg = lambda ser, a, b: (float(ser.loc[b]) / float(ser.loc[a]) - 1) * 100  # noqa: E731
    CSO_PRESS = "https://www.cso.ie/en/media/csoie/newsevents/documents/IrelandEconomicGrowthFigures.pdf"
    CSO_FAQ = "https://www.cso.ie/en/media/csoie/methods/nationalincomeandexpenditureannualresults/NIE_2016_FAQS.pdf"
    mg = _r("mne_gva").set_index("year")
    tcm = _r("tax_composition").set_index("year")
    mne_x = float(mg["gva_mne_dominated_sectors"].loc[2025] / mg["gva_mne_dominated_sectors"].loc[2013])
    oth_x = float(mg["gva_other_sectors"].loc[2025] / mg["gva_other_sectors"].loc[2013])
    inc13 = float((mg["gva_mne_dominated_sectors"].loc[2025] - mg["gva_mne_dominated_sectors"].loc[2013]) / (mg["gva_all_sectors"].loc[2025] - mg["gva_all_sectors"].loc[2013]) * 100)
    inc15 = float((mg["gva_mne_dominated_sectors"].loc[2025] - mg["gva_mne_dominated_sectors"].loc[2015]) / (mg["gva_all_sectors"].loc[2025] - mg["gva_all_sectors"].loc[2015]) * 100)
    ratio = na["gdp"] / na["gni_star"]
    cpi_x = float(cpi.loc[2025] / cpi.loc[2013])
    d["gva"] = {
        "years": [int(y) for y in mg.loc[2013:2025].index],
        "mne": [round(float(v) / 1000, 1) for v in mg.loc[2013:2025, "gva_mne_dominated_sectors"]],
        "other": [round(float(v) / 1000, 1) for v in mg.loc[2013:2025, "gva_other_sectors"]],
        "share": [round(float(v), 1) for v in mg.loc[2013:2025, "mne_dominated_share_pct"]],
    }
    d["callouts"] = {
        "items": [
            {"type": "band", "n": 1, "from": 2008, "to": 2012, "label": "Crash"},
            {"type": "point", "n": 2, "series": "GDP per head", "x": 2015, "lx": 2007.2, "ly": 352, "label": f"2015: GDP per head +{chg(gdp_pc, 2014, 2015):.0f}% in one year"},
            {"type": "range", "n": 3, "from": 2013, "to": 2025, "label": "2013 to 2025"},
        ],
        "explain": [
            f"<b>The crash, 2008 to 2012.</b> From 2007 to 2012 GDP per head fell {abs(chg(gdp_pc, 2007, 2012)):.0f}%, household consumption per head {abs(chg(cons, 2007, 2012)):.0f}% and GNI* per head {abs(chg(gni_pc, 2007, 2012)):.0f}% (real, per head).",
            f"<b>2015: a one-off step.</b> On this chart's measure GDP per head rose {chg(gdp_pc, 2014, 2015):.0f}% in 2015 (after {chg(gdp_pc, 2013, 2014):.0f}% in 2014), against {chg(gni_pc, 2014, 2015):.0f}% for GNI* and {chg(cons, 2014, 2015):.1f}% for household consumption. The CSO measured a 26.3% rise in real GDP for 2015 and called it unprecedented in OECD economies; in the same release personal consumption rose 4.5%, employment 2.6% and retail sales volume 8.2% (<a href=\"{CSO_PRESS}\">CSO press statement, 13 July 2016</a>). It later explained that the level shift was \"driven by relocations of entire balance sheets to Ireland\", dominated by intellectual property (<a href=\"{CSO_FAQ}\">CSO national income and expenditure 2016 FAQ</a>). Our figure differs from the CSO's because this chart divides nominal GDP by population and consumer prices instead of using the CSO's volume measure.",
            f"<b>2013 to 2025: the sustained rise.</b> Over these years GDP per head rose {float(gdp_pc.loc[2025] / gdp_pc.loc[2013]):.1f} times (real, per head), GNI* per head {float(gni_pc.loc[2025] / gni_pc.loc[2013]):.1f} times and household consumption per head {float(cons.loc[2025] / cons.loc[2013]):.1f} times. The CSO's quarterly accounts split value added between sectors dominated by foreign-owned multinationals and all other sectors (chart below). In current prices the multinational-dominated sectors grew {mne_x:.1f} times between 2013 and 2025, against {oth_x:.1f} times for all other sectors (consumer prices rose {(cpi_x - 1) * 100:.0f}% over the same years). Their share of total value added went from {float(mg['mne_dominated_share_pct'].loc[2013]):.0f}% to {float(mg['mne_dominated_share_pct'].loc[2025]):.0f}%, and they account for {inc13:.0f}% of the increase in value added since 2013 ({inc15:.0f}% of the increase after 2015's step). The gap between GDP and GNI* also widened: GDP was {float(ratio.loc[2013]):.2f} times GNI* in 2013 and {float(ratio.loc[2025]):.2f} times in 2025, and the difference is profit paid abroad and the effects of re-domiciled companies and of depreciation on relocated intellectual property and leased aircraft, which GNI* removes. Corporation tax receipts (CSO general government accounts) rose from EUR {float(tcm['corporation_tax'].loc[2013]) / 1000:.1f}bn to EUR {float(tcm['corporation_tax'].loc[2025]) / 1000:.1f}bn. GDP per head also swings: it fell {abs(chg(gdp_pc, 2022, 2023)):.0f}% in 2023 while consumption rose {chg(cons, 2022, 2023):.0f}%. The CSO has said that, because of the globalised nature of the economy, GDP and GNP do not always help to understand what is happening, and it publishes GNI*, which excludes re-domiciled companies and the depreciation of relocated intellectual property and leased aircraft.",
        ],
    }
    d["gov"] = {
        "Revenue per head": _series(gov.reset_index(), "year", "revenue_total_real_per_head"),
        "Spending per head": _series(gov.reset_index(), "year", "expenditure_total_real_per_head"),
        "Interest per head": _series(gov.reset_index(), "year", "exp_interest_real_per_head"),
    }
    ct = (taxc["corporation_tax"] / taxc["taxes_total"] * 100).reset_index().rename(columns={0: "ct"})
    d["ct_share"] = _series(ct, "year", "ct")
    cd = _r("cpi_detail").set_index("year")
    earn = _r("earnings").set_index("year")["avg_weekly_earnings"]
    wm = earn.loc[2025] / earn.loc[2008]
    items = [c for c in cd.columns if not c.endswith("_rel") and c != "all_items"]
    rel = sorted(((c.replace("_", " "), float(cd.loc[2025, c] / cd.loc[2008, c] / wm)) for c in items), key=lambda t: -t[1])
    d["costs_vs_wages"] = [[n, round(v, 2)] for n, v in rel]
    d["earnings_multiple"] = round(float(wm), 2)
    aff, ho = _r("affordability").set_index("year"), _r("housing").set_index("year")
    d["house_price_to_earnings"] = _series(aff.reset_index(), "year", "house_price_to_avg_earnings")
    al = _r("affordability_long")
    d["afford_long"] = {
        "Price / average weekly earnings x 52 (survey break 2006-2008)": _series(al, "year", "price_to_avg_earnings"),
        "Price / compensation per employee (1998 on, consistent)": _series(al, "year", "price_to_compensation_per_employee"),
    }
    d["mortgage_payment"] = {
        "% of average weekly earnings x 52": _series(al, "year", "payment_pct_of_avg_gross_earnings"),
        "% of compensation per employee": _series(al, "year", "payment_pct_of_compensation"),
    }
    wl = _r("waiting_lists_annual")
    d["wait_ipdc"] = {"Inpatient / day case, per 1,000 people": _series(wl[wl["list"] == "IPDC"], "year", "per_1000_population"),
                      "Waiting over 12 months (% of list)": _series(wl[wl["list"] == "IPDC"], "year", "pct_over_12m")}
    d["wait_op"] = {"Outpatient, per 1,000 people": _series(wl[wl["list"] == "OP"], "year", "per_1000_population"),
                    "Waiting over 12 months (% of list)": _series(wl[wl["list"] == "OP"], "year", "pct_over_12m")}
    d["wait_latest"] = {"year": int(wl["year"].max()), "ipdc_total": int(wl[(wl["list"] == "IPDC") & (wl["year"] == wl["year"].max())]["total"].iloc[0]),
                        "op_total": int(wl[(wl["list"] == "OP") & (wl["year"] == wl["year"].max())]["total"].iloc[0])}
    ct = pd.read_csv(ROOT_DIR / "data" / "curated" / "corporation_tax_concentration.csv").set_index("year")
    coh = pd.read_csv(ROOT_DIR / "data" / "curated" / "corporation_tax_top10_cohorts.csv").set_index("year")
    d["ct_top10_share"] = {"Share of net corporation tax paid by the 10 largest payers (%)": [[int(y), float(v)] for y, v in ct["top10_share_reported_pct"].items()]}
    t3 = ct.dropna(subset=["top100_companies_eur_m", "net_ct_total_eur_m"])
    d["ct_tiers"] = {
        "years": [int(y) for y in t3.index],
        "top10": [round(float(v) / 1000, 2) for v in t3["top10_companies_eur_m"]],
        "next90": [round(float(a - b) / 1000, 2) for a, b in zip(t3["top100_companies_eur_m"], t3["top10_companies_eur_m"])],
        "rest": [round(float(a - b) / 1000, 2) for a, b in zip(t3["net_ct_total_eur_m"], t3["top100_companies_eur_m"])],
    }
    t4 = ct.dropna(subset=["foreign_owned_mnc_eur_m"])
    d["ct_ownership"] = {
        "years": [int(y) for y in t4.index],
        "foreign": [round(float(v) / 1000, 2) for v in t4["foreign_owned_mnc_eur_m"]],
        "irish": [round(float(v) / 1000, 2) for v in t4["irish_owned_mnc_eur_m"]],
        "domestic": [round(float(v) / 1000, 2) for v in t4["non_mnc_domestic_eur_m"]],
        "share_foreign": [round(float(a) / float(b) * 100, 1) for a, b in zip(t4["foreign_owned_mnc_eur_m"], t4["net_ct_total_eur_m"])],
    }
    d["ct_cohort_2025"] = {"paid_2021": float(coh.loc[2021, "top10_of_2025_paid_eur_m"]), "paid_2025": float(coh.loc[2025, "top10_of_2025_paid_eur_m"])}
    d["ct_latest"] = {"year": 2025, "top10_pct": float(ct.loc[2025, "top10_share_reported_pct"]), "top100_pct": round(float(ct.loc[2025, "top100_companies_eur_m"] / ct.loc[2025, "net_ct_total_eur_m"] * 100), 0),
                      "foreign_pct": round(float(ct.loc[2025, "foreign_owned_mnc_eur_m"] / ct.loc[2025, "net_ct_total_eur_m"] * 100), 0), "top10_2010_pct": float(ct.loc[2010, "top10_share_reported_pct"])}
    wf = _r("welfare_rates").set_index("year")
    comp = _r("earnings").set_index("year")["compensation_per_employee_eur"].loc[1998:2023]
    d["welfare"] = {
        "State Pension (Contributory)": _series(wf.reset_index(), "year", "state_pension_contributory_index_1998"),
        "Jobseeker's Allowance (26+)": _series(wf.reset_index(), "year", "jobseekers_allowance_lt_index_1998"),
        "Consumer prices (CPI)": _series(wf.reset_index(), "year", "cpi_index_1998"),
        "Pay per employee (national accounts)": [[int(y), round(float(v / comp.loc[1998] * 100), 1)] for y, v in comp.items()],
    }
    d["welfare_share"] = {
        "Jobseeker's Allowance as % of average weekly pay": _series(wf.reset_index(), "year", "jobseekers_allowance_lt_pct_of_avg_weekly_compensation"),
        "State Pension as % of average weekly pay": _series(wf.reset_index(), "year", "state_pension_contributory_pct_of_avg_weekly_compensation"),
    }
    xc = _r("engine_crosscheck")
    ex = xc.groupby("year")["deduction_diff_pct_of_gross"].agg(lambda v: float(v.abs().max()))
    d["crosscheck"] = {"exact_years": [int(y) for y in ex.index if ex.loc[y] < 0.001], "gap_2024": round(float(ex.loc[2024]), 1), "gap_2025": round(float(ex.loc[2025]), 1)}
    d["rent_dublin_pct_earnings"] = _series(aff.reset_index(), "year", "rent_dublin_pct_avg_gross_earnings")
    median_pay = _r("earnings_distribution").set_index("year")["p50"]
    rents = {"Dublin": ho["rent_dublin_monthly"], "Other counties": ho["rent_other_counties_mean_monthly"]}
    d["rent_eur"] = {("Dublin" if n == "Dublin" else "Other counties (mean)"): [[int(y), round(float(v))] for y, v in s_.dropna().items()] for n, s_ in rents.items()}
    d["rent_pct"] = {
        "Dublin, % of average pay": _series(aff.reset_index(), "year", "rent_dublin_pct_avg_gross_earnings"),
        "Dublin, % of median pay": [[int(y), round(float(v), 3)] for y, v in (rents["Dublin"] * 1200 / median_pay).dropna().items()],
        "Other counties, % of average pay": _series(aff.reset_index(), "year", "rent_other_pct_avg_gross_earnings"),
        "Other counties, % of median pay": [[int(y), round(float(v), 3)] for y, v in (rents["Other counties"] * 1200 / median_pay).dropna().items()],
    }
    pn = _r("poverty_national")
    d["poverty"] = {
        "At risk of poverty (Eurostat, ECHP/SILC)": _series(pa.reset_index(), "year", "arop_rate"),
        "Consistent poverty (CSO)": _series(pn, "year", "consistent_poverty_rate"),
        "Enforced deprivation (CSO)": _series(pn, "year", "enforced_deprivation_rate"),
    }
    pt = _r("poverty_by_tenure")
    d["arop_tenure"] = {t: _series(pt[pt["tenure"] == t], "year", "arop_rate") for t in pt["tenure"].unique()}
    ine = _r("inequality")
    d["gini"] = _series(ine, "year", "gini_disposable_eurostat")
    peers = _r("peers")
    short = {"Ireland": "Ireland", "Denmark": "Denmark", "Netherlands": "Netherlands", "Finland": "Finland", "Austria": "Austria", "Germany": "Germany", "Sweden": "Sweden", "United Kingdom": "United Kingdom", "European Union - 27 countries (from 2020)": "EU27"}
    d["peers"] = {}
    for col in ["household_consumption_pps_per_head", "median_equiv_income_pps", "price_level_household_consumption_eu27_100", "arop_rate_pct", "gini_disposable", "housing_cost_overburden_pct"]:
        d["peers"][col] = {short[c]: _series(peers[peers["country"] == c], "year", col) for c in short if c in set(peers["country"])}
    lvl = _r("peers_level_household_consumption_pps_per_head")
    eu = lvl[lvl["is_eu27_member"]]
    d["level_note"] = {"year": int(lvl["reference_year"].iloc[0]), "ireland_1995": float(lvl["ireland_1995_value"].iloc[0]),
                       "lowest_eu": [[r["country"], round(float(r.iloc[2]), 0)] for _, r in eu.head(2).iterrows()],
                       "lowest_eu_ratio": round(float(eu["ratio_to_ireland_1995"].iloc[0]), 2)}
    j = _r("tax_journey")
    c = j[(j["scenario"] == "real_100000") & (j["coverage"] == "complete")].copy()
    c["k"] = k.reindex(c["year"]).values
    c["usc"] = c["usc"] + c["levies"].fillna(0)  # USC from 2011; health and income levies 2001-2010
    for col in ["income_tax", "usc", "prsi", "vat_estimate", "net_pay"]:
        c[col + "_real"] = c[col] * c["k"]
    d["journey"] = {"years": [int(y) for y in c["year"]]}
    d["journey"].update({col: [round(float(v), 0) for v in c[col + "_real"]] for col in ["net_pay", "income_tax", "usc", "prsi", "vat_estimate"]})
    d["journey"]["left_after_vat"] = [round(float(a - b), 0) for a, b in zip(c["net_pay_real"], c["vat_estimate_real"])]
    d["journey"]["direct_pct"] = [round(float(v), 1) for v in c["direct_tax_pct_gross"]]
    a = _r("tax_allocation")
    a = a[(a["scenario"] == "real_100000") & (a["year"] == 2025)].sort_values("euro", ascending=False)
    d["allocation_2025"] = [[r["function"], round(float(r["euro"]), 0), round(float(r["share_of_spending_pct"]), 1)] for _, r in a.iterrows()]
    d["allocation_shares_year"] = int(a["shares_year_used"].iloc[0])
    order = list(a["function"])  # spending areas, largest first in 2025; kept fixed so the diagram animates smoothly
    al = _r("tax_allocation")
    al = al[al["scenario"] == "real_100000"]
    shares = al.pivot(index="year", columns="function", values="share_of_spending_pct")[order].fillna(0)
    d["flow"] = {
        "functions": order,
        "years": [int(y) for y in shares.index],
        "shares": {int(y): [round(float(v), 3) for v in r_] for y, r_ in shares.iterrows()},
        "shares_year": {int(y): int(v) for y, v in al.groupby("year")["shares_year_used"].first().items()},
        "salaries": {},
    }
    d["flow"]["breakdowns"] = flow_breakdowns(order, d["flow"]["shares_year"])
    for sal in (30_000, 50_000, 100_000, 150_000):
        q = j[(j["scenario"] == f"real_{sal}") & (j["coverage"] == "complete")].set_index("year")
        kk = k.reindex(q.index)
        parts = pd.DataFrame({"it": q["income_tax"], "usc": q["usc"] + q["levies"].fillna(0), "prsi": q["prsi"], "vat": q["vat_estimate"], "keep": q["net_pay"] - q["vat_estimate"]}).mul(kk, axis=0)
        d["flow"]["salaries"][sal] = {int(y): [round(float(v), 1) for v in r_] for y, r_ in parts.iterrows()}
    row25 = c[c["year"] == 2025].iloc[0]
    d["tax2025"] = {k_: round(float(row25[k_]), 0) for k_ in ["income_tax", "usc", "prsi", "vat_estimate", "net_pay"]}
    s = _r("scorecard")
    d["scorecard"] = s.fillna("").to_dict("records")
    d["tiles"] = {
        "gdp": round(float(gdp_pc.loc[2025] / gdp_pc.loc[1995]), 2), "gni": round(float(gni_pc.loc[2025] / gni_pc.loc[1995]), 2),
        "cons": round(float(cons.loc[2025] / cons.loc[1995]), 2), "med": round(float(med.loc[2025] / med.loc[1995]), 2),
        "spend": round(float(((acc["expenditure_total"] - acc["exp_capital_transfers"]) * k / pop["population_thousands"]).loc[2024] / ((acc["expenditure_total"] - acc["exp_capital_transfers"]) * k / pop["population_thousands"]).loc[1995]), 2),
        "p2e": round(float(aff.loc[2025, "house_price_to_avg_earnings"]), 1), "p2e_2015": round(float(aff.loc[2015, "house_price_to_avg_earnings"]), 1),
    }
    return d


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ireland: rich country, struggling people?</title>
<meta name="description" content="A data-first look at Irish public finances and living standards since 1995, built from CSO, Eurostat, Revenue and other public data. Hypotheses are tested against criteria fixed in advance.">
<style>
:root{--bg:#fbfaf7;--card:#ffffff;--ink:#1d2330;--mute:#5d6678;--line:#e3e0d8;--accent:#1f5fbf;--ok:#1b7f5c;--no:#b3402a;--mix:#a86a00;--inc:#6b6f7b}
@media (prefers-color-scheme: dark){:root{--bg:#12151c;--card:#1a1f29;--ink:#e8eaf0;--mute:#9aa3b5;--line:#2c3342;--accent:#6aa3ff;--ok:#4fc79b;--no:#ff8a72;--mix:#f2b34d;--inc:#a1a6b4}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1040px;margin:0 auto;padding:0 16px 64px}
html{scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
h1{font-size:clamp(1.9rem,4.2vw,3rem);line-height:1.1;letter-spacing:-.02em;margin:10px 0 16px}
h2,#top{scroll-margin-top:64px}
.nav{position:sticky;top:0;z-index:40;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.nav-in{max-width:1360px;margin:0 auto;padding:0 16px;height:52px;display:flex;align-items:center;gap:16px;position:relative}
.brand{display:flex;align-items:center;gap:9px;color:var(--ink);text-decoration:none;font-weight:650;font-size:.95rem;white-space:nowrap}
.flag{display:flex;width:24px;height:16px;border-radius:4px;overflow:hidden;box-shadow:0 0 0 1px var(--line)}
.flag b{flex:1;background:#169b62}.flag b:nth-child(2){background:#fff}.flag b:nth-child(3){background:#ff883e}
.nav-links{display:flex;gap:2px;margin-left:auto}
.nav-links a{color:var(--mute);text-decoration:none;font-size:.82rem;padding:6px 8px;border-radius:999px;white-space:nowrap;transition:color .15s,background .15s}
.nav-links a:hover{color:var(--ink);background:var(--card)}
.nav-links a[aria-current]{color:#fff;background:#137a4f}
.nav-btn{display:none;margin-left:auto;font:inherit;font-size:.85rem;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:999px;padding:7px 14px;cursor:pointer}
.nav-btn::after{content:"";display:inline-block;width:6px;height:6px;margin-left:9px;border:solid currentColor;border-width:0 2px 2px 0;transform:translateY(-2px) rotate(45deg)}
@media (max-width:1279px){
  .nav-btn{display:block}
  .nav-links{display:none;position:absolute;top:48px;right:12px;flex-direction:column;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:8px;box-shadow:0 12px 32px rgba(0,0,0,.25);min-width:220px;max-height:calc(100vh - 70px);overflow-y:auto}
  .nav-links.open{display:flex}
  .nav-links a{font-size:.92rem;padding:10px 12px;border-radius:9px}
}
.hero{color:#f2f7f4;background:radial-gradient(900px 420px at 88% -10%,rgba(255,136,62,.22),transparent 65%),radial-gradient(900px 500px at 0% 110%,rgba(22,155,98,.35),transparent 65%),linear-gradient(135deg,#0a2a20,#0d1b22 70%);border-bottom:3px solid transparent;border-image:linear-gradient(90deg,#169b62 33.3%,#fff 33.3% 66.6%,#ff883e 66.6%) 1}
.hero-in{max-width:1200px;margin:0 auto;padding:56px 20px 52px;display:grid;grid-template-columns:1.08fr 1fr;gap:40px;align-items:center}
.eyebrow{margin:0;text-transform:uppercase;letter-spacing:.14em;font-size:.72rem;font-weight:600;color:#6fdcae}
.hero h1 em{font-style:normal;color:#ff9d5c}
.hero p.lede{color:#c4d3cc;font-size:1.08rem;max-width:54ch;margin:0 0 24px}
.hero-cta{display:flex;gap:10px;flex-wrap:wrap}
.btn{display:inline-block;padding:11px 20px;border-radius:999px;text-decoration:none;font-weight:600;font-size:.93rem;color:#f2f7f4;border:1px solid rgba(255,255,255,.28);transition:background .15s,transform .15s}
.btn:hover{background:rgba(255,255,255,.09);transform:translateY(-1px)}
.btn.primary{background:#169b62;border-color:#169b62}
.btn.primary:hover{background:#1bb071}
.hero-small{margin:22px 0 0;font-size:.78rem;color:#8fa59b;max-width:58ch}
.hero-art{margin:0;background:rgba(255,255,255,.045);border:1px solid rgba(255,255,255,.11);border-radius:20px;padding:18px 18px 10px;box-shadow:0 20px 50px rgba(0,0,0,.35)}
.hero-art svg{display:block;width:100%;height:auto}
.hero-art .draw{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 1.8s ease-out .2s forwards}
@keyframes draw{to{stroke-dashoffset:0}}
@media (prefers-reduced-motion:reduce){.hero-art .draw{animation:none;stroke-dashoffset:0}}
@media (max-width:880px){.hero-in{grid-template-columns:1fr;padding:36px 16px;gap:28px}}
h2{font-size:1.4rem;margin:48px 0 6px}
h3{font-size:1.05rem;margin:22px 0 4px}
p.lede{color:var(--mute);max-width:70ch;margin:0 0 8px}
p,li{max-width:75ch}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:22px 0}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
.tile b{display:block;font-size:1.8rem;line-height:1.1}
.tile span{color:var(--mute);font-size:.85rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin:12px 0}
.chart{position:relative;height:320px}
.chart.tall{height:420px}
.note{color:var(--mute);font-size:.88rem;margin:6px 0 0}
.notes{margin:10px 0 0;font-size:.88rem}
.notes summary{font-weight:600}
.notes ol{list-style:none;margin:10px 0 0;padding:0}
.notes li{position:relative;padding:0 0 10px 30px;max-width:80ch}
.notes .n{position:absolute;left:0;top:1px;width:20px;height:20px;border-radius:50%;background:var(--accent);color:#fff;font-weight:700;font-size:.75rem;display:flex;align-items:center;justify-content:center}
#tip{position:fixed;z-index:50;display:none;max-width:min(320px,calc(100vw - 24px));background:var(--card);color:var(--ink);border:1px solid var(--accent);border-radius:10px;padding:10px 12px;font-size:.84rem;line-height:1.45;box-shadow:0 6px 24px rgba(0,0,0,.25);pointer-events:none}
#tip b{display:block;margin-bottom:3px}
#tip.pinned{pointer-events:auto}
.callouts{list-style:none;margin:12px 0 0;padding:0;counter-reset:c}
.callouts li{position:relative;padding:0 0 10px 34px;font-size:.92rem;max-width:80ch}
.callouts li::before{counter-increment:c;content:counter(c);position:absolute;left:0;top:1px;width:22px;height:22px;border-radius:50%;background:var(--accent);color:#fff;font-weight:700;font-size:.8rem;display:flex;align-items:center;justify-content:center}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media(max-width:760px){.grid2{grid-template-columns:1fr}}
table{border-collapse:collapse;width:100%;font-size:.92rem}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--mute);font-weight:600}
.badge{display:inline-block;padding:2px 9px;border-radius:999px;font-size:.78rem;font-weight:700;color:#fff;white-space:nowrap}
.v-supported{background:var(--ok)}.v-not-supported{background:var(--no)}.v-mixed{background:var(--mix)}.v-inconclusive{background:var(--inc)}
details{margin:6px 0}
summary{cursor:pointer;color:var(--accent)}
.sc{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:10px 0}
.sc h3{margin:0 0 6px;font-size:1.02rem}
.sc p{margin:6px 0}
.small{font-size:.86rem;color:var(--mute)}
.warn{border-left:4px solid var(--mix);padding:6px 12px;background:var(--card);margin:12px 0}
a{color:var(--accent)}
.flow{padding:18px}
.fl-controls{display:flex;flex-wrap:wrap;gap:12px 24px;align-items:center}
.flow button{font:inherit;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:999px;padding:7px 14px;cursor:pointer}
.flow button:hover{border-color:var(--accent)}
.fl-chips{display:flex;gap:6px;flex-wrap:wrap}
.flow .fl-chips button[aria-pressed=true]{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600}
.fl-time{display:flex;gap:12px;align-items:center;flex:1 1 280px}
.fl-time input{flex:1;min-width:90px;accent-color:var(--accent)}
.fl-time output{font-size:1.9rem;font-weight:700;font-variant-numeric:tabular-nums;min-width:4.2ch;text-align:right}
.fl-head{margin:16px 0 4px;font-size:1.02rem}
.fl-draw svg{display:block;width:100%;height:auto}
.fl-link{opacity:.42;transition:opacity .15s}
.fl-link.on{opacity:.85}
.fl-draw text{transition:fill .12s}
.fl-draw text.on,.fl-draw g.on text{font-weight:800;fill:var(--ink)}
.fl-draw text.fl-huge.on{fill:#1b9e77}
.fl-row,.fl-fn{border-radius:6px}
.fl-draw .fl-row.on,.fl-draw .fl-fn.on .fl-row{font-weight:700}
.fl-draw div.on{background:color-mix(in srgb,var(--accent) 14%,transparent)}
.fl-draw .fl-stack i.on{filter:brightness(1.3)}
.fl-t{fill:var(--ink);font-size:14px;paint-order:stroke;stroke:var(--card);stroke-width:4px;stroke-linejoin:round}
.fl-b{font-size:15px;fill:var(--mute)}
.fl-big{font-size:22px;font-weight:700}
.fl-lab{font-size:15px;font-weight:600}
.fl-huge{font-size:38px;font-weight:800;fill:#1b9e77}
.fl-m{font-size:15px;fill:var(--mute)}
.fl-s{font-size:12.5px}
.fl-v{font-size:11.5px;fill:var(--mute)}
.fl-cats{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:14px}
.fl-cats span{font-size:.88rem;color:var(--mute);flex-basis:100%}
.flow .fl-cats button{font-size:.82rem;padding:5px 11px}
.flow .fl-cats button[aria-expanded=true]{background:var(--accent);border-color:var(--accent);color:#fff}
.fl-draw [data-k^=f]{cursor:pointer}
.fl-sub{margin-top:14px;border:1px solid var(--line);border-radius:12px;padding:14px;background:var(--bg)}
.fl-sub[hidden]{display:none}
.fl-sub-head{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.fl-sub-head h4{margin:0;font-size:1rem;flex:1 1 200px}
.flow .fl-sub-head button{background:var(--card)}
.fl-sub-year{font-size:1.5rem;font-weight:700;font-variant-numeric:tabular-nums}
.fl-sub-total{margin:6px 0 12px;font-size:.9rem}
.fl-sub .fl-track{background:var(--card)}
.fl-sub .fl-track i{transition:width .3s}
.fl-sub .fl-row small{color:var(--mute);min-width:3.4em;text-align:right;font-variant-numeric:tabular-nums}
.fl-sub .note{margin-top:10px}
.flow.side{position:relative;left:50%;transform:translateX(-50%);width:min(1320px,calc(100vw - 40px))}
.flow.side .fl-body{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:16px;align-items:start}
.flow.side .fl-sub{margin-top:0}
.flow.narrow .fl-cats{display:none}
.fl-bars .fl-fn{cursor:pointer;padding:2px 0}
.fl-bars .fl-row em{width:7px;height:7px;flex:none;border:solid var(--mute);border-width:0 2px 2px 0;transform:rotate(45deg) translate(-2px,-2px);transition:transform .2s}
.fl-bars .fl-fn[aria-expanded=true] .fl-row em{transform:rotate(225deg)}
.fl-bars .fl-slot .fl-sub{margin:4px 0 14px}
.answer{font-size:1.08rem;background:var(--card);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:12px;padding:16px 18px}
.findings{padding-left:1.4em;margin:20px 0}
.findings li{margin-bottom:14px;max-width:80ch}
.findings b{display:block}
.fl-info{min-height:2.8em;margin-top:6px;color:var(--mute);font-size:.88rem}
.fl-draw h4{margin:18px 0 8px;font-size:.95rem}
.fl-stack{display:flex;height:34px;border-radius:8px;overflow:hidden;margin-bottom:10px}
.fl-row{display:flex;gap:8px;align-items:center;padding:3px 0;font-size:.9rem}
.fl-row b{margin-left:auto;font-variant-numeric:tabular-nums}
.fl-dot{width:12px;height:12px;border-radius:4px;flex:none}
.fl-fn{margin-bottom:6px}
.fl-track{height:8px;border-radius:99px;background:var(--bg);overflow:hidden}
.fl-track i{display:block;height:100%;border-radius:99px}
@media print{.chart{height:260px}}
</style>
</head>
<body>
<nav class="nav" aria-label="Sections">
  <div class="nav-in">
    <a class="brand" href="#top"><i class="flag" aria-hidden="true"><b></b><b></b><b></b></i>Ireland&rsquo;s Finances</a>
    <button type="button" class="nav-btn" aria-expanded="false" aria-controls="nav-links"><span>Sections</span></button>
    <div class="nav-links" id="nav-links"></div>
  </div>
</nav>
<header class="hero" id="top">
  <div class="hero-in">
    <div class="hero-text">
      <p class="eyebrow">Public data &middot; 1995 to 2025</p>
      <h1>Ireland: a rich country with <em>struggling people?</em></h1>
      <p class="lede">Where your tax goes, what has happened to incomes, housing and services, and why one of Europe&rsquo;s richest economies doesn&rsquo;t feel that way to many of the people living in it.</p>
      <div class="hero-cta">
        <a class="btn primary" href="#conclusions">Read the conclusions</a>
        <a class="btn" href="tool.html">Try it with your own salary</a>
      </div>
      <p class="hero-small">Every number is computed from CSO, Eurostat, Revenue and Department of Finance data. Each test was written down before its result was calculated.</p>
    </div>
    <figure class="hero-art" id="hero_art"></figure>
  </div>
</header>
<main>

<h2 id="s1">1. Where one person's tax goes</h2>
<p>Follow a salary from left to right: what comes off in payroll taxes to leave your take-home pay, what goes in VAT when you spend it, and what all that tax is spent on. Pick a salary, then drag the year or press play. Amounts are in 2025 prices, so every year has the same buying power.</p>
<div class="card flow" id="flow"></div>
<details class="notes"><summary>How this is worked out, and its limits</summary>
<p class="note">A single PAYE employee with standard credits only. Income tax is from official Revenue and Department of Finance tables, USC and PRSI from 2011 onward are from published rates, and the 2001 to 2010 health levy, income levy and PRSI were derived from Eurostat net-earnings data (medium confidence). VAT is an estimate that assumes all take-home pay is spent, so it is an upper bound. Tax is split across spending areas in proportion to each area's share of total government spending that year (2025 uses 2024 shares). That is an illustration: no one's tax is earmarked for a particular service.</p>
<p class="note" id="journey_note"></p></details>
<div class="card"><h3>Income tax, USC and PRSI as a % of a EUR 100,000 salary</h3><div class="chart"><canvas id="c_journey"></canvas></div>
<p class="note">Same buying power every year (2025 prices). VAT is not included in this line.</p></div>

<div class="tiles" id="tiles"></div>

<h2 id="s2">2. "Rich on paper"</h2>
<p>Real (2025 prices) per-head measures, 1995 = 100. GDP per head is inflated by multinational activity; the household-side measures are what people actually have to spend.</p>
<div class="card"><div class="chart"><canvas id="c_index"></canvas></div>
<ol id="idx_callouts" class="callouts"></ol>
<h3>What drove the rise: value added by type of sector (EUR billion, current prices)</h3>
<div class="chart"><canvas id="c_gva"></canvas></div>
<p class="note">Source: CSO quarterly national accounts, gross value added for sectors dominated by foreign-owned multinational enterprises and for all other sectors; annual sums. Current prices, so inflation is included in both.</p>
<p class="note">Sources: CSO national accounts, population and CPI; CSO household accounts; Eurostat EU-SILC/ECHP for median income (1995 to 2001 is a different survey, 2002 is missing).</p></div>

<h2 id="s3">3. Government income and spending</h2>
<div class="grid2">
<div class="card"><h3>Per head, real (EUR, 2025 prices)</h3><div class="chart"><canvas id="c_gov"></canvas></div>
<p class="note">2009 and 2010 include one-off bank-rescue transfers. Source: CSO general government accounts.</p></div>
<div class="card"><h3>Corporation tax as % of all taxes</h3><div class="chart"><canvas id="c_ct"></canvas></div>
<p class="note">Source: CSO government revenue breakdown, 2000 onward.</p></div>
</div>

<h3>Who pays corporation tax</h3>
<p id="ct_intro"></p>
<div class="grid2">
<div class="card"><h3>Share paid by the 10 largest payers</h3><div class="chart"><canvas id="c_ct10"></canvas></div>
<p class="note">Net corporation tax receipts. The 10 largest are chosen each year by payments, so the group changes. 2024 and 2025 exclude the one-off Apple State-Aid receipts. Source: Revenue, Corporation Tax payments and returns reports.</p></div>
<div class="card"><h3>Who the money comes from (EUR billion)</h3><div class="chart"><canvas id="c_ctt"></canvas></div>
<p class="note">Largest 10 payers, the next 90 of the top 100, and all other companies. Source: Revenue.</p></div>
<div class="card"><h3>By ownership (EUR billion)</h3><div class="chart"><canvas id="c_cto"></canvas></div>
<p class="note">Foreign-owned multinationals, Irish-owned multinationals and domestic (non-multinational) companies. Source: Revenue.</p></div>
</div>
<p class="note" id="ct_note"></p>

<h2 id="s4">4. Costs against pay</h2>
<div class="card"><h3>Price rise 2008 to 2025 relative to average earnings (1.0 = same as earnings)</h3><div class="chart tall"><canvas id="c_costs"></canvas></div>
<p class="note" id="costs_note"></p></div>

<h2 id="s5">5. Housing</h2>
<div class="grid2">
<div class="card"><h3>Median house price / annual pay</h3><div class="chart"><canvas id="c_p2e"></canvas></div>
<p class="note">Prices before 2005 are ESTIMATED (CSO average-price growth anchored to 2005); 2005 to 2009 are back-cast from the price index. The earnings survey changes in 2006/2008, so the compensation series is the consistent one.</p></div>
<div class="card"><h3>Average rent (EUR a month)</h3><div class="chart"><canvas id="c_rent_eur"></canvas></div>
<p class="note">What rent actually costs, not adjusted for inflation or pay. RTB average rent from 2008. "Other counties" is an unweighted mean of 25 counties.</p></div>
<div class="card"><h3>Rent as a % of one person's gross pay</h3><div class="chart tall"><canvas id="c_rent"></canvas></div>
<p class="note">How big rent is next to pay. A flat line means rent and pay rose at the same rate, not that rent stood still. Average pay is pulled up by high earners; median pay is what the person in the middle earns (available from 2011, from a different CSO source).</p></div>
<div class="card"><h3>Mortgage payment as % of annual pay</h3><div class="chart"><canvas id="c_mort"></canvas></div>
<p class="note">Repayment on a mortgage of 90% of the median price over 30 years at the prevailing variable rate (building societies to 2007, Central Bank after). Illustrative: ignores deposits, fixed rates and lending rules. Rate data end in 2023.</p></div>
</div>

<h2 id="s6">6. Hospital waiting lists</h2>
<div class="grid2">
<div class="card"><h3>Inpatient and day-case list</h3><div class="chart"><canvas id="c_wip"></canvas></div>
<p class="note">NTPF open data, last snapshot of each year (2026: latest, November). Per 1,000 residents (CSO population).</p></div>
<div class="card"><h3>Outpatient list</h3><div class="chart"><canvas id="c_wop"></canvas></div>
<p class="note">Outpatient data start in 2018 in the files available. Waiting over 12 months is shown on the same axis as a percentage.</p></div>
</div>

<h2 id="s7">7. Poverty and inequality</h2>
<div class="grid2">
<div class="card"><h3>Poverty and deprivation (% of people)</h3><div class="chart"><canvas id="c_pov"></canvas></div>
<p class="note">At-risk-of-poverty is relative to median income; consistent poverty and enforced deprivation are about lacking essentials. 1995 to 2001 is Eurostat ECHP.</p></div>
<div class="card"><h3>At risk of poverty, by housing tenure</h3><div class="chart"><canvas id="c_ten"></canvas></div>
<p class="note">CSO SILC; 2004 to 2019 and 2020 onward are separate publications.</p></div>
</div>

<h2 id="s8">8. Welfare payments against prices and pay</h2>
<p>Weekly personal rates of the State Pension (Contributory) and Jobseeker's Allowance (long-term unemployment payment), 1998 = 100, against consumer prices and average pay per employee. This is descriptive: no test or verdict is attached.</p>
<div class="grid2">
<div class="card"><h3>Rates, prices and pay (1998 = 100)</h3><div class="chart"><canvas id="c_welf"></canvas></div>
<p class="note">Source: Department of Social Protection annual statistical reports; CSO CPI and national accounts. Rates are those in force on 1 January (mid-year for 1998 to 2001).</p></div>
<div class="card"><h3>Payment as % of average weekly pay</h3><div class="chart"><canvas id="c_wshare"></canvas></div>
<p class="note">Average weekly pay = compensation per employee / 52 (includes employer social contributions, so shares are understated).</p></div>
</div>

<h2 id="s9">9. How Ireland compares</h2>
<p id="peers_text"></p>
<div class="grid2">
<div class="card"><h3>Household consumption per head (PPS)</h3><div class="chart"><canvas id="p_cons"></canvas></div></div>
<div class="card"><h3>Price level of household consumption (EU27 = 100)</h3><div class="chart"><canvas id="p_price"></canvas></div></div>
<div class="card"><h3>At risk of poverty (%)</h3><div class="chart"><canvas id="p_arop"></canvas></div></div>
<div class="card"><h3>Median equivalised income (PPS)</h3><div class="chart"><canvas id="p_inc"></canvas></div></div>
</div>
<p class="note">Source: Eurostat. PPS adjusts for national price levels. Ireland's GDP-based ratios (tax take as % of GDP) are distorted and are not charted. The UK stops reporting around 2019/2020.</p>

<h2 id="conclusions">10. Conclusions</h2>
<div id="conclusions_body"></div>
<h3>How each idea was tested</h3>
<p>Before looking at the results, each idea was given a pass or fail test. The verdicts below follow mechanically from those tests, which have not been changed since. Where later data says more than a test measures, the card says so. They describe what moved together, not what caused what.</p>
<div id="scorecard"></div>

<h2 id="s11">11. How this was made, and what is missing</h2>
<div class="warn"><b>Read these limits before drawing conclusions.</b></div>
<ul>
<li><b>No housing cost series before 2005</b> (house prices) or 2008 (rents), so whether housing absorbed gains since 1995 cannot be tested directly; the 2012 to 2025 window is used.</li>
<li><b>Survey breaks.</b> Earnings surveys change in 2006/2008; poverty surveys change in 2002/2003 (ECHP to EU-SILC) and 2020. Marked wherever they occur.</li>
<li><b>Tax rules</b> are assembled from Revenue, Department of Finance and other official sources with a source and confidence flag per year. Net pay is complete from 2001; for 2001 to 2010 the health levy, income levy and PRSI are derived from Eurostat data (a fit, not an independent check). 1995 to 2000 are income tax only (PRSI and levy rules not found). Some 2022 to 2025 PRSI values are inferred and flagged.</li>
<li><b>Age-by-tenure cohorts</b> (for example a 30-year-old in 1995 vs 2025) cannot be built from open aggregates; they need the CSO's microdata.</li>
<li><b>Allocation of tax across spending</b> is proportional to each function's share of total spending, not a statement that a person's tax paid for a particular service.</li>
<li><b>Wealth</b> data exist only for 2018, 2020 and 2023.</li>
</ul>
<p class="small">Everything here is generated by <code>python -m irefin.report</code> from <code>data/processed</code>. Full source list, caveats per dataset and the tax rule sources are in <code>PLAN.md</code>, <code>data/processed/manifest*.json</code> and <code>data/rules/tax_rules.csv</code>.</p>
<p class="small"><b>About this page.</b> Built from public data: CSO (PxStat), Eurostat, the Revenue Commissioners, the Department of Finance, the Department of Social Protection, the Department of Housing, the National Treatment Purchase Fund and the Central Bank of Ireland. Each dataset stays subject to its publisher's terms of reuse (CSO data is published under CC BY 4.0 and Eurostat data is reused with attribution). This is analysis for information only, not tax, legal or financial advice, and figures can be wrong or incomplete. Every known limit is listed on the page and in the project notes. Code (MIT) and analysis, rules and processed data (CC BY 4.0): <a href="https://github.com/trenehan/ireland-finances">github.com/trenehan/ireland-finances</a>.</p>
</main>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<script>
const D = __DATA__;
const css = getComputedStyle(document.documentElement);
const INK = css.getPropertyValue('--ink').trim(), MUTE = css.getPropertyValue('--mute').trim(), LINE = css.getPropertyValue('--line').trim();
const PAL = ['#2a6fdb','#e07b00','#1b9e77','#c0397f','#7d8597','#8c5bd1','#b5a000','#2aa9c8','#d1493f'];
Chart.defaults.color = MUTE; Chart.defaults.borderColor = LINE; Chart.defaults.font.family = 'system-ui,-apple-system,Segoe UI,Roboto,sans-serif';
// Numbered markers on standout points. Hover (or tap) a marker for the explanation; D.notes is built by chart_notes.py.
const tip = document.createElement('div'); tip.id='tip'; tip.setAttribute('role','tooltip'); document.body.appendChild(tip);
let pinned = false;
const escHtml = s => String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const srcLink = n => n.src ? ` <a href="${escHtml(n.src[1])}" target="_blank" rel="noopener">Source: ${escHtml(n.src[0])}</a>` : '';
function showTip(n, cx, cy){
  tip.innerHTML = `<b>${escHtml(n.title)}</b>${escHtml(n.text)}${srcLink(n)}`;
  tip.style.display='block'; tip.classList.toggle('pinned', pinned);
  const w=tip.offsetWidth, h=tip.offsetHeight;
  tip.style.left = Math.max(8, Math.min(cx-w/2, innerWidth-w-8))+'px';
  tip.style.top = (cy+18+h < innerHeight ? cy+18 : Math.max(8, cy-h-18))+'px';
}
function hideTip(){ pinned=false; tip.style.display='none'; tip.classList.remove('pinned'); }
document.addEventListener('pointerdown', e=>{ if(pinned && !tip.contains(e.target) && e.target.tagName!=='CANVAS') hideTip(); });
addEventListener('scroll', ()=>{ if(!pinned) tip.style.display='none'; }, {passive:true});
document.addEventListener('keydown', e=>{ if(e.key==='Escape') hideTip(); });
function noteAnchor(chart, n){
  const {x,y} = chart.scales;
  if(chart.config.type==='line'){
    const i = chart.data.datasets.findIndex(d=>d.label===n.series);
    if(i<0 || !chart.isDatasetVisible(i)) return null;
    const p = chart.data.datasets[i].data.find(q=>q.x===n.x);
    return p ? [x.getPixelForValue(p.x), y.getPixelForValue(p.y)] : null;
  }
  const i = chart.data.labels.indexOf(n.x); if(i<0) return null;
  if(chart.options.indexAxis==='y') return [x.getPixelForValue(chart.data.datasets[0].data[i]), y.getPixelForValue(i)];
  let top = 0; chart.data.datasets.forEach((d,k)=>{ if(chart.isDatasetVisible(k)) top += d.data[i]; });
  return [x.getPixelForValue(i), y.getPixelForValue(top)];
}
Chart.register({id:'notes',
  afterDatasetsDraw(chart){
    const list = (D.notes||{})[chart.canvas.id]; if(!list) return;
    const {ctx, chartArea:a} = chart, ACC = css.getPropertyValue('--accent').trim();
    const horizontal = chart.options.indexAxis==='y';
    chart.$marks = [];
    ctx.save();
    list.forEach((n,k)=>{
      const p = noteAnchor(chart, n); if(!p) return;
      let bx = p[0], by = p[1];
      if(horizontal){ bx = p[0]-16; }
      else { by = p[1]-24; if(by < a.top+10) by = p[1]+26; bx = Math.max(a.left+10, Math.min(bx, a.right-10));
        ctx.beginPath(); ctx.moveTo(p[0],p[1]); ctx.lineTo(bx,by); ctx.strokeStyle=ACC; ctx.lineWidth=1.25; ctx.stroke();
        ctx.beginPath(); ctx.arc(p[0],p[1],3.5,0,7); ctx.fillStyle=ACC; ctx.fill(); }
      ctx.beginPath(); ctx.arc(bx,by,10,0,7); ctx.fillStyle=ACC; ctx.fill(); ctx.lineWidth=1.5; ctx.strokeStyle='#fff'; ctx.stroke();
      ctx.fillStyle='#fff'; ctx.font='bold 11px system-ui'; ctx.textAlign='center'; ctx.textBaseline='middle'; ctx.fillText(String(k+1), bx, by+0.5);
      chart.$marks.push({x:bx, y:by, n});
    });
    ctx.restore();
  },
  afterInit(chart){
    if(!(D.notes||{})[chart.canvas.id]) return;
    const c = chart.canvas;
    const hit = e => { const r=c.getBoundingClientRect(), px=e.clientX-r.left, py=e.clientY-r.top; return (chart.$marks||[]).find(m=>Math.hypot(m.x-px,m.y-py) < (e.pointerType==='touch'?22:14)); };
    c.addEventListener('pointermove', e=>{ if(pinned || e.pointerType==='touch') return; const m=hit(e); c.style.cursor = m?'pointer':''; if(m) showTip(m.n, e.clientX, e.clientY); else tip.style.display='none'; });
    c.addEventListener('pointerleave', ()=>{ if(!pinned) tip.style.display='none'; });
    c.addEventListener('click', e=>{ const m=hit(e); if(m){ pinned=true; showTip(m.n, e.clientX, e.clientY); } else hideTip(); });
  }
});
const opts = (extra={}) => Object.assign({responsive:true,maintainAspectRatio:false,interaction:{mode:'nearest',intersect:false,axis:'x'},plugins:{legend:{position:'bottom',labels:{boxWidth:12}}},scales:{x:{type:'linear',ticks:{callback:v=>String(v)},grid:{display:false}},y:{beginAtZero:false}}},extra);
const line = (id, series, o={}) => new Chart(document.getElementById(id), {type:'line',data:{datasets:Object.entries(series).map(([n,pts],i)=>({label:n,data:pts.map(p=>({x:p[0],y:p[1]})),borderColor:PAL[i%PAL.length],backgroundColor:PAL[i%PAL.length],borderWidth:n==='Ireland'?3:2,pointRadius:0,tension:.15,spanGaps:false}))},options:opts(o)});
const fmt = n => n.toLocaleString('en-IE',{maximumFractionDigits:0});

// tiles
const T = D.tiles;
document.getElementById('tiles').innerHTML = [
 [T.gdp+'x','Real GDP per head, 1995 to 2025'],[T.cons+'x','Real consumption per head'],[T.med+'x','Real median income (equivalised)'],
 [T.spend+'x','Real government spending per head (excl. capital transfers), 1995 to 2024'],[T.p2e+' vs '+T.p2e_2015,'House price / earnings, 2025 vs 2015']
].map(t=>`<div class="tile"><b>${t[0]}</b><span>${t[1]}</span></div>`).join('');

const calloutPlugin = {id:'callouts', afterDatasetsDraw(chart){
  const {ctx, chartArea:a, scales:{x,y}} = chart; const CARD = css.getPropertyValue('--card').trim(), ACC = css.getPropertyValue('--accent').trim();
  const narrow = chart.width < 460;
  const badge=(cx,cy,n)=>{ctx.beginPath();ctx.arc(cx,cy,9,0,7);ctx.fillStyle=ACC;ctx.fill();ctx.fillStyle='#fff';ctx.font='bold 11px system-ui';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(String(n),cx,cy+0.5);};
  ctx.save();
  for(const c of D.callouts.items){
    if(c.type==='range'){ const x0=x.getPixelForValue(c.from), x1=x.getPixelForValue(c.to); ctx.fillStyle='rgba(106,163,255,0.07)'; ctx.fillRect(x0,a.top,x1-x0,a.bottom-a.top); ctx.strokeStyle=ACC; ctx.lineWidth=1; ctx.setLineDash([4,4]); ctx.beginPath(); ctx.moveTo(x0,a.top); ctx.lineTo(x0,a.bottom); ctx.stroke(); ctx.setLineDash([]); badge(x1-16,a.top+14,c.n); if(!narrow){ctx.fillStyle=MUTE;ctx.font='11px system-ui';ctx.textAlign='right';ctx.textBaseline='top';ctx.fillText(c.label,x1-30,a.top+8);} continue; }
    if(c.type==='band'){ const x0=x.getPixelForValue(c.from), x1=x.getPixelForValue(c.to); ctx.fillStyle='rgba(125,133,151,0.16)'; ctx.fillRect(x0,a.top,x1-x0,a.bottom-a.top); badge((x0+x1)/2,a.top+14,c.n); if(!narrow){ctx.fillStyle=MUTE;ctx.font='11px system-ui';ctx.textAlign='center';ctx.textBaseline='top';ctx.fillText(c.label,(x0+x1)/2,a.top+28);} continue; }
    const ds = chart.data.datasets.find(d=>d.label===c.series); const pt = ds.data.find(p=>p.x===c.x); const px=x.getPixelForValue(c.x), py=y.getPixelForValue(pt.y);
    ctx.beginPath(); ctx.arc(px,py,6,0,7); ctx.lineWidth=2; ctx.strokeStyle=ACC; ctx.stroke();
    const lx=x.getPixelForValue(c.lx), ly=y.getPixelForValue(c.ly);
    ctx.font='12px system-ui'; const maxW=150, words=c.label.split(' '), lines=[]; let cur='';
    for(const w of words){ const t=cur?cur+' '+w:w; if(ctx.measureText(t).width>maxW && cur){lines.push(cur);cur=w;} else cur=t; } lines.push(cur);
    const boxW = narrow? 22 : Math.max(...lines.map(l=>ctx.measureText(l).width))+38, boxH = narrow? 22 : lines.length*15+12;
    ctx.beginPath(); ctx.moveTo(lx+boxW/2, ly+boxH/2); ctx.lineTo(px,py); ctx.lineWidth=1.5; ctx.strokeStyle=ACC; ctx.stroke();
    if(narrow){ badge(lx+11,ly+11,c.n); continue; }
    ctx.fillStyle=CARD; ctx.strokeStyle=ACC; ctx.lineWidth=1.5; ctx.beginPath(); ctx.roundRect(lx,ly,boxW,boxH,6); ctx.fill(); ctx.stroke();
    badge(lx+15,ly+boxH/2,c.n);
    ctx.fillStyle=css.getPropertyValue('--ink').trim(); ctx.font='12px system-ui'; ctx.textAlign='left'; ctx.textBaseline='middle';
    lines.forEach((l,i)=>ctx.fillText(l,lx+29,ly+8+i*15+ (boxH-12-lines.length*15)/2 + 7));
  }
  ctx.restore();
}};
new Chart(document.getElementById('c_index'), {type:'line', plugins:[calloutPlugin], data:{datasets:Object.entries(D.index_1995).map(([n,pts],i)=>({label:n,data:pts.map(p=>({x:p[0],y:p[1]})),borderColor:PAL[i%PAL.length],backgroundColor:PAL[i%PAL.length],borderWidth:2,pointRadius:0,tension:.15}))}, options:opts({scales:{x:{type:'linear',min:1995,max:2025,grid:{display:false}},y:{min:80,max:450,title:{display:true,text:'1995 = 100'}}}})});
new Chart(document.getElementById('c_gva'),{type:'bar',data:{labels:D.gva.years,datasets:[{label:'Sectors dominated by foreign-owned multinationals',data:D.gva.mne,backgroundColor:PAL[8]},{label:'All other sectors',data:D.gva.other,backgroundColor:PAL[1]}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'bottom'},tooltip:{callbacks:{footer:items=>'Multinational-dominated share: '+D.gva.share[items[0].dataIndex]+'%'}}},scales:{x:{stacked:true,grid:{display:false}},y:{stacked:true,title:{display:true,text:'EUR billion'}}}}});
document.getElementById('idx_callouts').innerHTML = D.callouts.explain.map(t=>`<li>${t}</li>`).join('');
line('c_gov', D.gov);
const L=D.ct_latest;
document.getElementById('ct_intro').textContent = `Revenue does not publish who the payers are, so individual companies cannot be named from official data. It does publish how concentrated the tax is. In ${L.year} the 10 largest payers paid ${L.top10_pct}% of net corporation tax, up from ${L.top10_2010_pct}% in 2010; the top 100 paid about ${L.top100_pct}%, and foreign-owned multinationals paid about ${L.foreign_pct}%.`;
line('c_ct10', D.ct_top10_share, {plugins:{legend:{display:false}},scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true,max:70,title:{display:true,text:'% of net CT'}}}});
const stackBar=(id,years,sets)=>new Chart(document.getElementById(id),{type:'bar',data:{labels:years,datasets:sets.map((s,i)=>({label:s[0],data:s[1],backgroundColor:s[2]}))},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'bottom'}},scales:{x:{stacked:true,grid:{display:false}},y:{stacked:true,title:{display:true,text:'EUR billion'}}}}});
stackBar('c_ctt', D.ct_tiers.years, [['10 largest payers',D.ct_tiers.top10,PAL[8]],['Next 90 of the top 100',D.ct_tiers.next90,PAL[1]],['All other companies',D.ct_tiers.rest,PAL[4]]]);
stackBar('c_cto', D.ct_ownership.years, [['Foreign-owned multinationals',D.ct_ownership.foreign,PAL[0]],['Irish-owned multinationals',D.ct_ownership.irish,PAL[2]],['Domestic companies',D.ct_ownership.domestic,PAL[4]]]);
document.getElementById('ct_note').innerHTML = `The group of largest payers changes: the ten largest payers of ${L.year} paid EUR ${(D.ct_cohort_2025.paid_2021/1000).toFixed(1)}bn in 2021 and EUR ${(D.ct_cohort_2025.paid_2025/1000).toFixed(1)}bn in ${L.year} (Revenue, Table 2). Press analysis of company accounts, not Revenue data, has named some of the biggest contributors: see <a href="https://www.irishtimes.com/business/economy/2026/02/19/three-multinational-companies-paid-close-to-50-of-states-corporate-tax-in-2024/">the Irish Times, 19 February 2026</a>. The 2024 and 2025 figures exclude the one-off CJEU receipts.`;
line('c_ct', {'Corporation tax share':D.ct_share}, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true,title:{display:true,text:'% of taxes'}}}});
new Chart(document.getElementById('c_costs'),{type:'bar',data:{labels:D.costs_vs_wages.map(r=>r[0]),datasets:[{label:'Price rise / earnings rise',data:D.costs_vs_wages.map(r=>r[1]),backgroundColor:D.costs_vs_wages.map(r=>r[1]>=1.2?PAL[8]:(r[1]<=0.8?PAL[2]:PAL[4]))}]},options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{beginAtZero:true},y:{grid:{display:false}}}}});
document.getElementById('costs_note').textContent = `Average weekly earnings rose ${D.earnings_multiple}x over the same period. Red: at least 20% faster than earnings; green: at least 20% slower. CPI prices are after subsidies.`;
line('c_p2e', D.afford_long, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true,title:{display:true,text:'years of pay'}}}});
line('c_mort', D.mortgage_payment, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true,title:{display:true,text:'% of pay'}}}});
line('c_wip', D.wait_ipdc, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true}}});
line('c_wop', D.wait_op, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true}}});
line('c_rent_eur', D.rent_eur, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true,title:{display:true,text:'EUR a month'}}}});
line('c_rent', D.rent_pct, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true,title:{display:true,text:'% of gross earnings'}}}});
line('c_welf', D.welfare, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:false,title:{display:true,text:'1998 = 100'}}}});
line('c_wshare', D.welfare_share, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true,title:{display:true,text:'% of average weekly pay'}}}});
line('c_pov', D.poverty, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true,title:{display:true,text:'% of people'}}}});
line('c_ten', D.arop_tenure, {scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true}}});
const P = D.peers;
line('p_cons', P.household_consumption_pps_per_head); line('p_price', P.price_level_household_consumption_eu27_100);
line('p_arop', P.arop_rate_pct,{scales:{x:{type:'linear',grid:{display:false}},y:{beginAtZero:true}}}); line('p_inc', P.median_equiv_income_pps);
document.getElementById('peers_text').textContent = `In ${D.level_note.year}, Ireland's household consumption per head (PPS) is ${fmt(P.household_consumption_pps_per_head.Ireland.slice(-1)[0][1])}, against ${fmt(D.level_note.ireland_1995)} in 1995 when it was at the EU average. No EU member state is now as low as Ireland was in 1995: the lowest are ${D.level_note.lowest_eu.map(c=>c[0]+' ('+fmt(c[1])+')').join(' and ')}, about ${D.level_note.lowest_eu_ratio}x Ireland's 1995 level. Ireland's price level for household consumption rose from ${P.price_level_household_consumption_eu27_100.Ireland[0][1]} (EU27 = 100) to ${P.price_level_household_consumption_eu27_100.Ireland.slice(-1)[0][1]}.`;

const J = D.journey;
line('c_journey', {'Income tax, USC and PRSI (% of salary)': J.years.map((y,i)=>[y, J.direct_pct[i]])}, {plugins:{legend:{display:false}},scales:{x:{type:'linear',min:2001,max:2025,grid:{display:false},ticks:{callback:v=>String(v)}},y:{suggestedMin:25,suggestedMax:42,title:{display:true,text:'% of salary'}}}});
document.getElementById('journey_note').textContent = `Cross-check: the tax calculator matches Eurostat's published net earnings for a single person exactly for ${D.crosscheck.exact_years[0]} to ${D.crosscheck.exact_years.slice(-1)[0]} at every earnings level from 50% to 167% of the average wage. For 2024 and 2025 Eurostat's deductions are lower by up to ${D.crosscheck.gap_2024}% and ${D.crosscheck.gap_2025}% of gross, which matches the renters' tax credit (EUR750 and EUR1,000) not modelled here, plus a PRSI rate difference.`;
__FLOW_JS__
const esc = s => String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
document.getElementById('conclusions_body').innerHTML = `<p class="answer">${esc(D.conclusions.answer)}</p><ol class="findings">${D.conclusions.findings.map(f=>`<li><b>${esc(f.title)}</b> ${esc(f.text)}</li>`).join('')}</ol><p class="note">${esc(D.conclusions.limit)}</p>`;
document.getElementById('scorecard').innerHTML = D.scorecard.map(r=>`<div class="sc"><h3><span class="badge v-${r.verdict.replace(' ','-')}">${r.verdict.toUpperCase()}</span> &nbsp;${esc(r.id)}: ${esc(r.hypothesis)}</h3>
<p>${esc(r.evidence)}</p>
${r.also_note?`<p class="small">${esc(r.also_note)}</p>`:''}
<details><summary>Criterion set in advance, and what would change the verdict</summary><p class="small"><b>Criterion:</b> ${esc(r.criterion)}</p><p class="small"><b>Would change it:</b> ${esc(r.would_change)}</p><p class="small"><b>Data:</b> ${esc(r.data)}</p></details></div>`).join('');
for(const [id, list] of Object.entries(D.notes||{})){
  const box = document.getElementById(id).closest('.chart');
  const el = document.createElement('details'); el.className='notes';
  el.innerHTML = `<summary>What explains ${list.length>1?'the standout movements ('+list.length+')':'the standout movement'}</summary><ol>`
    + list.map((n,k)=>`<li><span class="n">${k+1}</span><b>${escHtml(String(n.x))}: ${escHtml(n.title)}.</b> ${escHtml(n.text)}${srcLink(n)}</li>`).join('') + '</ol>';
  box.after(el);
}
// header graphic (drawn from the same series as section 2) and section navigation
(()=>{
  const lines = [['GDP per head','GDP per head','#ff9d5c'],['Personal consumption per head','What households spend','#4fd69c']];
  const W=520,H=300,L=10,R=12,T=58,B=28, all=lines.flatMap(l=>D.index_1995[l[0]]);
  const x0=Math.min(...all.map(p=>p[0])), x1=Math.max(...all.map(p=>p[0])), y1=Math.max(...all.map(p=>p[1]))*1.04, y0=80;
  const X=v=>L+(v-x0)/(x1-x0)*(W-L-R), Y=v=>H-B-(v-y0)/(y1-y0)*(H-T-B);
  let o = `<defs>${lines.map((l,i)=>`<linearGradient id="hg${i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${l[2]}" stop-opacity=".32"/><stop offset="1" stop-color="${l[2]}" stop-opacity="0"/></linearGradient>`).join('')}</defs>`;
  [.25,.5,.75,1].forEach(f=>{ const y=H-B-f*(H-T-B); o+=`<line x1="${L}" x2="${W-R}" y1="${y}" y2="${y}" stroke="#fff" stroke-opacity=".07"/>`; });
  lines.forEach((l,i)=>{
    const pts=D.index_1995[l[0]], path=pts.map((p,k)=>(k?'L':'M')+X(p[0]).toFixed(1)+','+Y(p[1]).toFixed(1)).join(''), e=pts[pts.length-1];
    o+=`<path d="${path}L${X(e[0])},${H-B}L${X(pts[0][0])},${H-B}Z" fill="url(#hg${i})"/><path class="draw" pathLength="1" d="${path}" fill="none" stroke="${l[2]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${X(e[0])}" cy="${Y(e[1])}" r="5" fill="${l[2]}"/>`;
    const tx=L+i*245;
    o+=`<text x="${tx}" y="28" fill="${l[2]}" font-size="30" font-weight="750">${(e[1]/100).toFixed(1)}&#215;</text><text x="${tx}" y="47" fill="#c4d3cc" font-size="12.5">${l[1]}</text>`;
  });
  o+=`<text x="${L}" y="${H-8}" fill="#8fa59b" font-size="11">${x0}</text><text x="${W/2}" y="${H-8}" fill="#8fa59b" font-size="11" text-anchor="middle">per person, after inflation</text><text x="${W-R}" y="${H-8}" fill="#8fa59b" font-size="11" text-anchor="end">${x1}</text>`;
  document.getElementById('hero_art').innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Since ${x0}, GDP per head has grown far faster than what households spend per head">${o}</svg>`;

  const names = ['Your tax','GDP','Government','Costs','Housing','Hospitals','Poverty','Welfare','Europe','Conclusions','Method'];
  const heads = [...document.querySelectorAll('main h2')], box = document.getElementById('nav-links'), btn = document.querySelector('.nav-btn');
  const links = heads.map((h,i)=>{ if(!h.id) h.id='s'+(i+1); const a=document.createElement('a'); a.href='#'+h.id; a.textContent=names[i]||h.textContent; box.appendChild(a); return a; });
  const close = ()=>{ box.classList.remove('open'); btn.setAttribute('aria-expanded','false'); };
  btn.addEventListener('click', e=>{ e.stopPropagation(); btn.setAttribute('aria-expanded', String(box.classList.toggle('open'))); });
  document.addEventListener('click', e=>{ if(!box.contains(e.target)) close(); });
  box.addEventListener('click', close);
  document.addEventListener('keydown', e=>{ if(e.key==='Escape') close(); });
  const spy = ()=>{
    let cur = -1; heads.forEach((h,i)=>{ if(h.getBoundingClientRect().top < 140) cur=i; });
    links.forEach((a,i)=> i===cur ? a.setAttribute('aria-current','true') : a.removeAttribute('aria-current'));
    btn.firstElementChild.textContent = cur<0 ? 'Sections' : names[cur];
  };
  addEventListener('scroll', spy, {passive:true}); spy();
})();
</script>
</body>
</html>
"""


def build() -> Path:
    REPORT.mkdir(exist_ok=True)
    data = build_data()
    data["notes"] = chart_notes.build()
    data["conclusions"] = conclusions.build()
    flow_js = (Path(__file__).resolve().parent / "static" / "tax_flow.js").read_text(encoding="utf-8")
    page = TEMPLATE.replace("__FLOW_JS__", flow_js).replace("__DATA__", json.dumps(data, ensure_ascii=False))
    out = REPORT / "index.html"
    out.write_text(page, encoding="utf-8")
    return out


if __name__ == "__main__":
    p = build()
    print(p, p.stat().st_size, "bytes")
