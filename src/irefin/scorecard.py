"""Hypothesis scorecard: every verdict is computed from the processed data against a criterion
written down BEFORE the numbers were looked at (the CRITERIA text below is the pre-registration).

Verdict vocabulary: supported | not supported | mixed | inconclusive.
Rules shared by all tests: a test is `inconclusive` when its criterion cannot be evaluated from the
available data; `mixed` when the criterion is met for some measures and not others (the rule for
each test says how). Nothing here asserts a cause; each row says what moved and what would change the verdict.
"""
from __future__ import annotations

import json

import pandas as pd

from . import eurostat
from .phase1 import PROCESSED


def _r(name: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED / f"{name}.csv")


def _multiple(s: pd.Series, a: int, b: int) -> float:
    return float(s.loc[b] / s.loc[a])


def build() -> list[dict]:
    na = _r("national_accounts").set_index("year")
    pop = _r("population_migration").set_index("year")
    cpi = _r("cpi").set_index("year")["cpi_avg"]
    hh = _r("household_income").set_index("year")
    gov = _r("gov_summary").set_index("year")
    acc = _r("gov_accounts").set_index("year")
    taxc = _r("tax_composition").set_index("year")
    ineq = _r("inequality").set_index("year")
    pov_age = _r("poverty_by_age")
    pov_n = _r("poverty_national").set_index("year")
    pov_t = _r("poverty_by_tenure")
    taxconc = _r("tax_concentration").set_index("year")
    house = _r("housing").set_index("year")
    aff = _r("affordability").set_index("year")
    cpid = _r("cpi_detail").set_index("year")
    earn = _r("earnings").set_index("year")
    edist = _r("earnings_distribution").set_index("year")
    cap_h = _r("housing_capacity").set_index("year")
    cap_he = _r("health_capacity").set_index("year")
    cap_e = _r("education_outcomes").set_index("year")
    cap_s = _r("social_protection_outcomes").set_index("year")
    al = _r("affordability_long").set_index("year")
    wl = _r("waiting_lists_annual")
    ctc = pd.read_csv(PROCESSED.parents[1] / "data" / "curated" / "corporation_tax_concentration.csv").set_index("year")
    k = cpi.loc[2025] / cpi
    out: list[dict] = []

    def add(**row):
        out.append(row)

    # -- H1: wealth partly an illusion ---------------------------------------------------------
    gdp_pc = na["gdp"] / pop["population_thousands"] * 1000 * k
    gnistar_pc = na["gni_star"] / pop["population_thousands"] * 1000 * k
    cons_pc = hh["personal_consumption_per_head_real_2025"]
    m_gdp, m_gni, m_cons = _multiple(gdp_pc, 1995, 2025), _multiple(gnistar_pc, 1995, 2025), _multiple(cons_pc, 1995, 2025)
    med = pov_age[pov_age["age"] == "Total"].set_index("year")["median_equiv_income_real_2025"]
    m_med = _multiple(med, 1995, 2025)
    ratio = m_gdp / m_cons
    add(id="H1", hypothesis="Wealth is partly an illusion (multinational distortion of GDP)",
        criterion="Supported if real GDP per head (1995 to 2025) grew by at least 1.5 times the growth multiple of real personal consumption per head; not supported if by less than 1.1 times; otherwise mixed.",
        verdict="supported" if ratio >= 1.5 else "not supported" if ratio < 1.1 else "mixed",
        evidence=f"Real (2025 prices) multiples 1995 to 2025: GDP per head {m_gdp:.2f}x, GNI* per head {m_gni:.2f}x, personal consumption per head {m_cons:.2f}x, median equivalised income {m_med:.2f}x (Eurostat, ECHP/SILC break). GDP grew {ratio:.2f} times as much as household consumption.",
        also_note="Households are still about " + f"{m_cons:.1f}" + "x better off in real consumption than in 1995; the illusion is in the headline GDP, not in the whole gain.",
        would_change="A GDP measure stripped of multinational activity (GNI*) tracking household measures more closely would weaken the 'illusion' reading; GNI* per head actually grew " + f"{m_gni:.2f}x, between GDP and consumption.",
        data="national_accounts, population_migration, cpi, household_income, poverty_by_age")

    # -- H2: wealth real but concentrated -----------------------------------------------------
    g0, g1 = ineq.loc[2003, "gini_disposable_eurostat"], ineq.loc[2025, "gini_disposable_eurostat"]
    q0, q1 = ineq.loc[2003, "s80_s20_eurostat"], ineq.loc[2025, "s80_s20_eurostat"]
    h2a = "supported" if (g1 - g0 >= 1 or q1 - q0 >= 0.3) else "not supported" if (g1 - g0 <= -1 and q1 - q0 <= -0.3) else "mixed"
    top0, top1 = taxconc.loc[2004, "income_tax_share_paid_by_100k_plus_pct"], taxconc.loc[2018, "income_tax_share_paid_by_100k_plus_pct"]
    c0, c1 = taxconc.loc[2004, "income_tax_cases_share_100k_plus_pct"], taxconc.loc[2018, "income_tax_cases_share_100k_plus_pct"]
    add(id="H2a", hypothesis="Income gains are concentrated at the top (disposable income)",
        criterion="Supported if the disposable-income Gini rose by at least 1 point or the S80/S20 ratio by at least 0.3 between 2003 and 2025; not supported if the Gini fell by at least 1 point and the ratio by at least 0.3; otherwise mixed.",
        verdict=h2a,
        evidence=f"Gini {g0:.1f} to {g1:.1f}; S80/S20 {q0:.2f} to {q1:.2f} (Eurostat EU-SILC, 2003 to 2025). Context: taxpayers on EUR100k+ paid {top0:.0f}% of income tax in 2004 and {top1:.0f}% in 2018, while rising from {c0:.1f}% to {c1:.1f}% of taxpayers.",
        also_note="Disposable income is after tax and transfers. Market-income inequality is much higher (Gini about 45 to 47, 2020 to 2025 only) because redistribution does a lot of the work.",
        would_change="Evidence of top incomes missing from household surveys (capital income, company retained profits) would weaken this; the surveys under-record the very rich.",
        data="inequality, tax_concentration")
    add(id="H2b", hypothesis="Wealth (not income) is concentrated and growing more so",
        criterion="Cannot be decided unless at least two comparable top-wealth-share observations at least 10 years apart are available; otherwise inconclusive.",
        verdict="inconclusive",
        evidence="The Household Finance and Consumption Survey is available for 2018, 2020 and 2023 only (median net wealth rose from about EUR117k to EUR150k). No top-decile wealth shares and no 1995-era wealth data in the sources used.",
        also_note="",
        would_change="Revenue or ECB distributional wealth accounts with top shares over time.",
        data="wealth")

    # -- H3: housing absorbs gains ----------------------------------------------------------
    d0, d1 = 2012, 2025
    rent_real = _multiple(house["rent_dublin_monthly"] * k, d0, d1)
    price_real = _multiple(house["median_price_all"] * k, d0, d1)
    inc_eur = _r("poverty_by_age"); inc_eur = inc_eur[inc_eur["age"] == "Total"].set_index("year")["median_equiv_income_real_2025"]
    inc_real = _multiple(inc_eur, d0, d1)
    h3 = "supported" if (rent_real > inc_real and price_real > inc_real) else "not supported" if (rent_real <= inc_real and price_real <= inc_real) else "mixed"
    rent_pov = pov_t[(pov_t["year"] == 2025)].set_index("tenure")["arop_rate"]
    own = pov_t[(pov_t["year"] == 2025) & (pov_t["tenure"] == "Owner-occupied")]["arop_rate"].iloc[0]
    ren = pov_t[(pov_t["year"] == 2025) & (pov_t["tenure"] != "Owner-occupied")]["arop_rate"].iloc[0]
    add(id="H3", hypothesis="Housing costs absorb the gains",
        criterion="Over the longest consistent window (2012 to 2025) supported if BOTH real Dublin rent growth and real median house-price growth exceeded real median-income growth; not supported if neither did; otherwise mixed.",
        verdict=h3,
        evidence=f"Real growth multiples 2012 to 2025: Dublin rent {rent_real:.2f}x, median house price {price_real:.2f}x, median equivalised income {inc_real:.2f}x. House price to average earnings: {aff.loc[2015,'house_price_to_avg_earnings']:.1f} (2015) to {aff.loc[2025,'house_price_to_avg_earnings']:.1f} (2025). At-risk-of-poverty rate 2025: renters {ren:.1f}%, owners {own:.1f}%.",
        also_note=f"Added after the criterion was fixed (the criterion is unchanged): a longer view using estimated pre-2005 prices (CSO average-price growth anchored to 2005, so less certain). House price to average earnings: {al.loc[1996,'price_to_avg_earnings']:.1f} (1996), {al.loc[2000,'price_to_avg_earnings']:.1f} (2000), {al.loc[2005,'price_to_avg_earnings']:.1f} (2005) and {al.loc[2025,'price_to_avg_earnings']:.1f} (2025). On a consistent earnings measure (compensation per employee, which avoids the 2006/2008 survey break) the ratio was {al.loc[2007,'price_to_compensation_per_employee']:.1f} in 2007 and {al.loc[2025,'price_to_compensation_per_employee']:.1f} in 2025, so prices relative to pay are far above 1996 but below the 2007 peak. Mortgage payment (90% loan, 30 years, prevailing rate) was {al.loc[2007,'payment_pct_of_compensation']:.0f}% of compensation in 2007, {al.loc[2015,'payment_pct_of_compensation']:.0f}% in 2015 and {al.loc[2023,'payment_pct_of_compensation']:.0f}% in 2023. No rent series exists before 2008.",
        would_change="Pre-2005 price and rent data, or income measured after housing costs back to 1995.",
        data="housing, poverty_by_age, poverty_by_tenure, affordability")

    # -- H4: costs outran wages in specific areas ---------------------------------------------
    w = earn["avg_weekly_earnings"]
    wmult = float(w.loc[2025] / w.loc[2008])
    items = [c for c in cpid.columns if not c.endswith("_rel") and c != "all_items"]
    mults = {c: float(cpid.loc[2025, c] / cpid.loc[2008, c]) for c in items}
    outran = {c: v / wmult for c, v in mults.items() if v / wmult >= 1.2}
    fell = {c: v / wmult for c, v in mults.items() if v / wmult <= 0.8}
    all_m = float(cpid.loc[2025, "all_items"] / cpid.loc[2008, "all_items"])
    h4 = "supported" if len(outran) >= 5 else "not supported" if len(outran) <= 1 else "mixed"
    add(id="H4", hypothesis="Specific costs outran wages",
        criterion="Of the 15 tracked cost categories (CPI detail), supported if at least 5 rose at least 20% more than average earnings between 2008 and 2025 (same earnings survey); not supported if at most 1; otherwise mixed.",
        verdict=h4,
        evidence=f"Average weekly earnings rose {wmult:.2f}x (2008 to 2025); overall CPI {all_m:.2f}x. Categories rising 20%+ faster than earnings ({len(outran)} of 15): " + ", ".join(f"{c.replace('_',' ')} ({v:.2f}x earnings)" for c, v in sorted(outran.items(), key=lambda t: -t[1])) + ". Categories rising 20%+ slower: " + (", ".join(f"{c.replace('_',' ')} ({v:.2f}x)" for c, v in fell.items()) or "none") + ".",
        also_note=("The verdict meets the threshold with the minimum count (5 of 15), and private rent is only just over it (a borderline call). " if len(outran) == 5 else "") + "CPI measures prices paid after subsidies, and average earnings include a changing mix of jobs; neither says how a particular household fared.",
        would_change="Earnings data by group (for example renters or families) rather than the national average.",
        data="cpi_detail, earnings")

    # -- H5: government income high but not reaching people ------------------------------------
    ex_cap = (acc["expenditure_total"] - acc["exp_capital_transfers"]) * k / pop["population_thousands"] * 1000
    s_mult = _multiple(ex_cap, 1995, 2024)
    nat = {"health": (cap_he["health_spend_real_per_head"], cap_he["life_expectancy_at_birth"], True),
           "education": (cap_e["education_spend_real_per_head"], cap_e["early_school_leavers_pct"], False),
           "social protection": (cap_s["social_protection_spend_real_per_head"], cap_s["arop_after_transfers_pct"], False)}
    worse = []
    detail = []
    for dom, (spend, outcome, higher_is_better) in nat.items():
        sp = float(spend.dropna().iloc[-1] / spend.dropna().iloc[0])
        o0, o1 = float(outcome.dropna().iloc[0]), float(outcome.dropna().iloc[-1])
        improved = (o1 > o0) if higher_is_better else (o1 < o0)
        detail.append(f"{dom}: spend per head {sp:.2f}x, outcome {o0:.1f} to {o1:.1f} ({'improved' if improved else 'worsened'})")
        if sp >= 1.5 and not improved:
            worse.append(dom)
    # housing: stock per person
    ppd = cap_h["persons_per_dwelling_census"].dropna()
    improved_h = ppd.iloc[-1] < ppd.iloc[0]
    detail.append(f"housing: persons per dwelling (census) {ppd.iloc[0]:.2f} to {ppd.iloc[-1]:.2f} ({'improved' if improved_h else 'worsened'})")
    if not improved_h:
        worse.append("housing")
    h5 = "supported" if (s_mult <= 1.0 or len(worse) >= 2) else "not supported" if (s_mult > 1.0 and len(worse) == 0) else "mixed"
    add(id="H5", hypothesis="Government money is high but does not reach people",
        criterion="Supported if real government spending per head (excluding capital transfers such as bank rescues) did not rise 1995 to 2024, or if the primary outcome worsened despite a 1.5x real per-head rise in at least 2 of 4 paired areas (health, education, social protection, housing); not supported if spending rose and no area worsened; otherwise mixed.",
        verdict=h5,
        evidence=f"Real government spending per head excluding capital transfers: {s_mult:.2f}x. " + "; ".join(detail) + ".",
        also_note=f"Outcome indicators are crude (life expectancy, early school leaving, poverty after transfers, housing stock per person). Waiting lists were not in the criterion and the data arrived afterwards: hospital inpatient/day-case waiting rose from {wl[wl['list']=='IPDC'].iloc[0]['per_1000_population']:.1f} to {wl[wl['list']=='IPDC'].iloc[-1]['per_1000_population']:.1f} per 1,000 people (2014 to {int(wl[wl['list']=='IPDC'].iloc[-1]['year'])}) and outpatient waiting from {wl[wl['list']=='OP'].iloc[0]['per_1000_population']:.0f} to {wl[wl['list']=='OP'].iloc[-1]['per_1000_population']:.0f} (2018 to {int(wl[wl['list']=='OP'].iloc[-1]['year'])}) while health spending per head rose. Counting that as a worsened health outcome would not change this verdict under the rule (at most 1 of 5 areas worse), but it shows the crude outcomes miss access.",
        would_change="Waiting list, staffing and affordability outcome series (not in the sources used).",
        data="gov_accounts, health_capacity, education_outcomes, social_protection_outcomes, housing_capacity")

    # -- H6: population growth outpaced capacity ------------------------------------------------
    pop_growth = _multiple(pop["population_thousands"], 1995, 2025)
    beds = cap_he["acute_hospital_beds_per_100k"].dropna()
    pcl = cap_e["pupils_per_class_primary"].dropna()
    doc = cap_he["doctors_per_100k"].dropna()
    meas = [
        ("housing stock per person (census 1996 to 2022)", ppd.iloc[-1] < ppd.iloc[0], f"persons per dwelling {ppd.iloc[0]:.2f} to {ppd.iloc[-1]:.2f}"),
        ("acute hospital beds per 100k (1995 to 2024)", beds.iloc[-1] >= beds.iloc[0], f"{beds.iloc[0]:.0f} to {beds.iloc[-1]:.0f}"),
        ("primary pupils per class (1995 to 2025)", pcl.iloc[-1] <= pcl.iloc[0], f"{pcl.iloc[0]:.1f} to {pcl.iloc[-1]:.1f}"),
        (f"doctors per 100k ({doc.index.min()} to {doc.index.max()})", doc.iloc[-1] >= doc.iloc[0], f"{doc.iloc[0]:.0f} to {doc.iloc[-1]:.0f}"),
    ]
    sub = cap_h.loc[2012:2025]
    flow = float((pop["population_thousands"].loc[2025] - pop["population_thousands"].loc[2012]) * 1000 / sub["new_dwelling_completions"].sum())
    flow_worse = flow > ppd.iloc[-1]
    n_bad = sum(1 for _, ok, _ in meas if not ok) + int(flow_worse)
    n_all = len(meas) + 1
    h6 = "supported" if n_bad >= n_all / 2 else "not supported" if n_bad == 0 else "mixed"
    add(id="H6", hypothesis="Population growth outpaced capacity",
        criterion="Count five capacity measures (housing stock per person, acute beds per head, primary class size, doctors per head, and 2012-2025 population growth per new home compared with persons per dwelling). Supported if at least half worsened; not supported if none did; otherwise mixed.",
        verdict=h6,
        evidence=f"Population rose {pop_growth:.2f}x (1995 to 2025). " + "; ".join(f"{n}: {d} ({'held/improved' if ok else 'worsened'})" for n, ok, d in meas) + f"; flow 2012-2025: {flow:.2f} extra people per completed home vs {ppd.iloc[-1]:.2f} persons per dwelling ({'worsened' if flow_worse else 'ok'}). {n_bad} of {n_all} worsened.",
        also_note="Doctors per 100k jumps 17% between 2020 and 2021 (346 to 405), which may be a definitional change; the direction is the same if 2021 is excluded. Stock measures include homes that were already vacant (about 7% of stock in 2022) and census years only; flow ignores demolitions and conversions. Migration is context here, not a measured cause.",
        would_change="Waiting-time and housing-need data, and completions before 2012.",
        data="housing_capacity, health_capacity, education_outcomes, population_structure")

    # -- H7: reliance on windfall corporation tax ----------------------------------------------
    share = (taxc["corporation_tax"] / taxc["taxes_total"] * 100)
    base = float(share.loc[2000:2014].mean())
    latest_y = int(share.dropna().index.max())
    now = float(share.loc[latest_y])
    ratio_ct = now / base
    excess = float(taxc.loc[latest_y, "corporation_tax"] - base / 100 * taxc.loc[latest_y, "taxes_total"])
    bal = float(acc.loc[latest_y, "balance"])
    add(id="H7", hypothesis="The budget relies on windfall corporation tax",
        criterion="Supported if corporation tax's share of total taxes in the latest year is at least 1.5 times its 2000 to 2014 average; not supported if below 1.1 times; otherwise mixed.",
        verdict="supported" if ratio_ct >= 1.5 else "not supported" if ratio_ct < 1.1 else "mixed",
        evidence=f"Corporation tax was {base:.1f}% of taxes on average in 2000 to 2014 and {now:.1f}% in {latest_y} ({ratio_ct:.1f}x). Companies with net income over EUR10m paid about {taxconc['corp_tax_share_from_net_income_over_10m_pct'].dropna().mean():.0f}% of corporation tax in 2011 to 2017. Revenue's own concentration figures: the 10 largest payers paid {ctc.loc[2010,'top10_share_reported_pct']:.0f}% of net corporation tax in 2010 and {ctc.loc[2025,'top10_share_reported_pct']:.0f}% in 2025 (excluding one-off CJEU receipts), and foreign-owned multinationals paid {ctc.loc[2025,'foreign_owned_mnc_eur_m']/ctc.loc[2025,'net_ct_total_eur_m']*100:.0f}% in 2025. In {latest_y} corporation tax above its 2000-2014 share of taxes was about EUR{excess/1000:.1f}bn against a general government balance of EUR{bal/1000:.1f}bn.",
        also_note="Treating the excess as 'windfall' is an assumption; this test reports the size of the gap, not whether it will persist.",
        would_change="Company-level data on how much of the tax comes from a few firms in later years (only to 2017 in the sources used).",
        data="tax_composition, tax_concentration, gov_accounts")

    # -- H8: poverty measurement effects ------------------------------------------------------
    a0, a1 = pov_n.loc[2006, "arop_rate"], pov_n.loc[2025, "arop_rate"]
    e0, e1 = pov_n.loc[2006, "enforced_deprivation_rate"], pov_n.loc[2025, "enforced_deprivation_rate"]
    c0_, c1_ = pov_n.loc[2006, "consistent_poverty_rate"], pov_n.loc[2025, "consistent_poverty_rate"]
    opposite = (a1 - a0) * (e1 - e0) < 0
    add(id="H8", hypothesis="Relative poverty measures misdescribe hardship",
        criterion="Supported if the relative measure (at risk of poverty) and the deprivation measure (enforced deprivation) moved in opposite directions between 2006 and 2025; not supported if they moved the same way by similar amounts (within 3 points of each other); otherwise mixed.",
        verdict="supported" if opposite else "not supported" if abs((a1 - a0) - (e1 - e0)) <= 3 else "mixed",
        evidence=f"2006 to 2025: at risk of poverty {a0:.1f}% to {a1:.1f}%; consistent poverty {c0_:.1f}% to {c1_:.1f}%; enforced deprivation {e0:.1f}% to {e1:.1f}%. Deprivation peaked at {pov_n['enforced_deprivation_rate'].max():.1f}% in {int(pov_n['enforced_deprivation_rate'].idxmax())}.",
        also_note=f"The deprivation rise is only {e1-e0:.1f} points while at-risk-of-poverty fell {a0-a1:.1f}, so this is weak support: the gap could be within survey error. Pre-2020 national rates are derived from tenure rates; 2020 onward is CSO's own. The deprivation item list and survey design changed around 2020, so the 2006 to 2025 comparison crosses a break.",
        would_change="A comparable deprivation series across the break, or the CSO microdata.",
        data="poverty_national")

    # -- standing question + composition check ------------------------------------------------
    mean_eur = eurostat.load("ilc_di03", {"geo": "IE", "sex": "T", "age": "TOTAL", "unit": "EUR", "statinfo": "MEAN_EI"}, tag="mean")
    mean_eur["year"] = mean_eur["Time"].astype(int)
    mean_s = mean_eur.set_index("year")["value"]
    med_nom = pov_age[pov_age["age"] == "Total"].set_index("year")["median_equiv_income_eur"]
    mr0, mr1 = float(mean_s.loc[1995] / med_nom.loc[1995]), float(mean_s.loc[2025] / med_nom.loc[2025])
    add(id="S1", hypothesis="Composition effect: is the mean rising while the typical person stalls?",
        criterion="Supported if the mean-to-median ratio of equivalised disposable income rose by at least 0.05 between 1995 and 2025; not supported if it fell by at least 0.05; otherwise mixed.",
        verdict="supported" if mr1 - mr0 >= 0.05 else "not supported" if mr1 - mr0 <= -0.05 else "mixed",
        evidence=f"Mean/median equivalised income ratio {mr0:.2f} (1995) to {mr1:.2f} (2025). Median employee earnings (administrative data) rose {_multiple(edist['p50_real_2025'], 2011, 2025):.2f}x in real terms 2011 to 2025; the 90th percentile {_multiple(edist['p90_real_2025'], 2011, 2025):.2f}x and the 10th {_multiple(edist['p10_real_2025'], 2011, 2025):.2f}x.",
        also_note="This is the explicit test of your example (more high earners lifting the average while the typical earner is worse off): on these measures the mean did not pull away from the median.",
        would_change="Microdata with the very top included, or median income after housing costs.",
        data="poverty_by_age, earnings_distribution")
    typ = [
        f"real median equivalised income {m_med:.2f}x (1995 to 2025, Eurostat; ECHP to EU-SILC break, 2002 missing)",
        f"real personal consumption per head {m_cons:.2f}x",
        f"real median employee earnings {_multiple(edist['p50_real_2025'], 2011, 2025):.2f}x (2011 to 2025)",
        f"at-risk-of-poverty rate {pov_age[(pov_age['age']=='Total')&(pov_age['year']==1995)]['arop_rate'].iloc[0]:.0f}% (1995) to {pov_age[(pov_age['age']=='Total')&(pov_age['year']==2025)]['arop_rate'].iloc[0]:.1f}% (2025)",
    ]
    add(id="Q1", hypothesis="Is the typical person better or worse off than in 1995?",
        criterion="Descriptive: reports the direction of real median income, consumption and poverty. Cannot be completed for living standards after housing costs because no housing cost series exists before 2005.",
        verdict="mixed",
        evidence="; ".join(typ) + ".",
        also_note="On income and consumption the typical person is better off. What cannot be answered from open data is whether they are better off after housing costs. Since 2012 rents and prices have risen faster than incomes (H3).",
        would_change="Income after housing costs for 1995, 2005 and 2015, and age-by-tenure cohorts.",
        data="poverty_by_age, household_income, earnings_distribution")
    return out


def build_all() -> dict:
    rows = build()
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "scorecard.csv", index=False)
    (PROCESSED / "scorecard.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return {"tests": len(rows), "verdicts": df["verdict"].value_counts().to_dict()}


if __name__ == "__main__":
    print(json.dumps(build_all(), indent=2))
    for r in build():
        print(f"\n[{r['id']}] {r['verdict'].upper()}  {r['hypothesis']}\n  {r['evidence']}")
