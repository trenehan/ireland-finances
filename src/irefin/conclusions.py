"""The plain-English conclusions at the end of the report.

Numbers are computed from the processed tables. The wording asserts directions ("rose", "fell"),
so tests/test_phase7.py checks those directions still hold when the data is refreshed.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .phase1 import PROCESSED


def _t(name: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED / f"{name}.csv").set_index("year")


def build() -> dict:
    na, pop, cpi = _t("national_accounts"), _t("population_migration")["population_thousands"], _t("cpi")["cpi_avg"]
    k = cpi[2025] / cpi
    gdp_pc = na["gdp"] / pop * k
    cons = _t("household_income")["personal_consumption_per_head_real_2025"]
    age = pd.read_csv(PROCESSED / "poverty_by_age.csv")
    med = age[age["age"] == "Total"].set_index("year")["median_equiv_income_real_2025"]
    dist = _t("earnings_distribution")
    gini = _t("inequality")["gini_disposable_eurostat"]
    al = _t("affordability_long")["price_to_compensation_per_employee"]
    rent = _t("housing")["rent_dublin_monthly"]
    ten = pd.read_csv(PROCESSED / "poverty_by_tenure.csv").query("year == 2025")
    owner = ten[ten["tenure"] == "Owner-occupied"]["arop_rate"].iloc[0]
    renter = ten[ten["tenure"] != "Owner-occupied"]["arop_rate"].iloc[0]
    cpid, pay = _t("cpi_detail"), _t("earnings")["avg_weekly_earnings"]
    rel = {c: cpid.loc[2025, c] / cpid.loc[2008, c] / (pay[2025] / pay[2008]) for c in ["health_insurance", "gas", "electricity", "food", "childcare"]}
    health = _t("health_capacity")
    spend = health["health_spend_real_per_head"].dropna()
    beds = health["acute_hospital_beds_per_100k"].dropna()
    wl = pd.read_csv(PROCESSED / "waiting_lists_annual.csv")
    ip = wl[wl["list"] == "IPDC"].set_index("year")["per_1000_population"]
    op = wl[wl["list"] == "OP"].set_index("year")["per_1000_population"]
    homes = _t("housing_capacity").loc[2012:2025, "new_dwelling_completions"].sum()
    pn = _t("poverty_national")
    tax = _t("tax_composition")
    ct_share = tax["corporation_tax"] / tax["taxes_total"] * 100
    ct = pd.read_csv(PROCESSED.parents[1] / "data" / "curated" / "corporation_tax_concentration.csv").set_index("year")
    j = pd.read_csv(PROCESSED / "tax_journey.csv")
    direct = j[j["scenario"] == "real_100000"].set_index("year")["direct_tax_pct_gross"]

    f = {
        "gdp_x": gdp_pc[2025] / gdp_pc[1995], "cons_x": cons[2025] / cons[1995], "median_x": med[2025] / med[1995],
        "median_pay_real_pct": (dist.loc[2025, "p50_real_2025"] / dist.loc[2011, "p50_real_2025"] - 1) * 100,
        "gini_2003": gini[2003], "gini_2025": gini[2025],
        "home_1998": al[1998], "home_2007": al[2007], "home_2013": al[2013], "home_2025": al[2025],
        "rent_2011": rent[2011], "rent_2025": rent[2025],
        "rent_median_2011": rent[2011] * 1200 / dist.loc[2011, "p50"], "rent_median_2025": rent[2025] * 1200 / dist.loc[2025, "p50"],
        "owner": owner, "renter": renter, **rel,
        "health_x": spend.iloc[-1] / spend.iloc[0], "health_from": int(spend.index[0]),
        "ip_from": ip.iloc[0], "ip_to": ip.iloc[-1], "ip_y0": int(ip.index[0]), "ip_y1": int(ip.index[-1]),
        "op_from": op.iloc[0], "op_to": op.iloc[-1], "op_y0": int(op.index[0]),
        "beds_from": beds.iloc[0], "beds_to": beds.iloc[-1], "beds_y0": int(beds.index[0]), "beds_y1": int(beds.index[-1]),
        "people_per_new_home": (pop[2025] - pop[2012]) * 1000 / homes,
        "arop_2006": pn.loc[2006, "arop_rate"], "arop_2025": pn.loc[2025, "arop_rate"],
        "dep_2006": pn.loc[2006, "enforced_deprivation_rate"], "dep_2025": pn.loc[2025, "enforced_deprivation_rate"],
        "tax_2008": direct[2008], "tax_2025": direct[2025],
        "ct_2014": ct_share[2014], "ct_2025": ct_share[2025],
        "top10": ct.loc[2025, "top10_share_reported_pct"], "foreign": ct.loc[2025, "foreign_owned_mnc_eur_m"] / ct.loc[2025, "net_ct_total_eur_m"] * 100,
    }

    findings = [
        ("Ireland is rich, but nowhere near as rich as GDP says.",
         "After inflation, GDP per head is {gdp_x:.1f} times what it was in 1995. What households actually consume per head is {cons_x:.1f} times. Much of the gap is multinational activity that is booked here."),
        ("On income, the typical person is better off than in 1995.",
         "Median household income is {median_x:.1f} times its 1995 level after inflation, and income after tax and welfare is more evenly shared than it was (Gini {gini_2003:.1f} in 2003, {gini_2025:.1f} in 2025). The idea that only the top gained is not supported by these figures. Recent progress for the middle earner has been slower: median employee pay rose {median_pay_real_pct:.0f}% after inflation between 2011 and 2025."),
        ("Housing is where it has gone most wrong.",
         "A typical home cost {home_1998:.1f} years of average pay in 1998 and costs {home_2025:.1f} now: below the {home_2007:.1f} of the bubble, but far above the {home_2013:.1f} of 2013. Average Dublin rent has gone from €{rent_2011:,.0f} a month in 2011 to €{rent_2025:,.0f}, or from {rent_median_2011:.0f}% to {rent_median_2025:.0f}% of one median earner's gross pay. {renter:.0f}% of renters are at risk of poverty, against {owner:.0f}% of owners."),
        ("Some essentials have outrun pay, while others have not.",
         "Measured against average earnings, health insurance is {health_insurance:.1f} times as expensive as it was in 2008, gas {gas:.1f} times and electricity {electricity:.1f} times. Food and childcare prices rose more slowly than earnings."),
        ("Much more is spent on services, but they are harder to get.",
         "Health spending per head is {health_x:.1f} times its {health_from} level after inflation, and people live longer. Yet there are {beds_to:.0f} acute hospital beds per 100,000 people, down from {beds_from:.0f} in {beds_y0}. The inpatient and day-case waiting list went from {ip_from:.0f} to {ip_to:.0f} per 1,000 people ({ip_y0} to {ip_y1}), and the outpatient list from {op_from:.0f} to {op_to:.0f} (from {op_y0}). Since 2012 the population has grown by {people_per_new_home:.1f} people for every new home completed."),
        ("Fewer people are poor on paper, but no fewer are going without.",
         "The share at risk of poverty, which is relative to median income, fell from {arop_2006:.1f}% in 2006 to {arop_2025:.1f}% in 2025. The share unable to afford basic essentials was {dep_2006:.1f}% then and {dep_2025:.1f}% now. The survey changed along the way, so this comparison is a rough one."),
        ("Higher earners hand over more than they did before the crash.",
         "On a salary with the buying power of €100,000 today, income tax, USC or levies and PRSI took {tax_2008:.1f}% in 2008 and take {tax_2025:.1f}% in 2025. That is before VAT."),
        ("The State's finances lean heavily on a handful of foreign companies.",
         "Corporation tax has gone from {ct_2014:.0f}% of all tax in 2014 to {ct_2025:.0f}% in 2025. Foreign-owned multinationals pay {foreign:.0f}% of it, and just 10 companies pay {top10:.0f}%."),
    ]
    return {
        "facts": {key: float(v) for key, v in f.items()},
        "answer": "So why do so many people feel poor in a rich country? The data suggests it is less about what people earn and more about what it takes to get a secure life with it. Incomes rose. A home, and timely access to services, got harder to come by. Someone who bought years ago can be doing well while someone on the same salary who is renting now is struggling, and national averages blend the two together.",
        "limit": "That reading fits the evidence here, but it is not proof of cause. Two things that would test it properly, income after housing costs back to 1995 and how wealth is shared over time, are not available in open data.",
        "findings": [{"title": t, "text": b.format(**f)} for t, b in findings],
    }
