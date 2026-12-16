"""Explanations of the standout movements on the report's charts.

`build()` returns {canvas id: [note, ...]}. A note is anchored to a point (`x`, plus `series` on line charts) and
shown as a numbered marker with a tooltip, and again in a list under the chart.

Conventions:
- Numbers are computed from the processed tables, not typed in.
- A cause that does not follow from our own data carries a link to the source that states it.
- Where no explanation has been established, the note says so rather than offering one.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .phase1 import PROCESSED

ROOT = Path(__file__).resolve().parents[2]

SRC = {
    "promissory": ["Minister for Finance, Dáil answer, 8 May 2012", "https://www.oireachtas.ie/en/debates/question/2012-05-08/102/"],
    "covid_spend": ["CSO, Government Finance Statistics, October 2021", "https://www.cso.ie/en/csolatestnews/pressreleases/2021pressreleases/pressstatementgovernmentfinancestatisticsoctober2021results"],
    "apple": ["CSO, Government Finance Statistics 2024", "https://www.cso.ie/en/releasesandpublications/ep/p-gfsa/governmentfinancestatistics2024october2025/keyfindings"],
    "ct2015": ["Revenue, An Analysis of Corporation Tax Receipts in 2014-2015", "https://www.revenue.ie/en/corporate/documents/research/corporation-tax-receipts-2014-2015.pdf"],
    "ct2020": ["Revenue, Corporation Tax: 2020 payments", "https://www.revenue.ie/en/corporate/documents/research/ct-analysis-2021.pdf"],
    "ct2022": ["Revenue, Corporation Tax: 2022 payments", "https://www.revenue.ie/en/corporate/documents/research/ct-analysis-2023.pdf"],
    "gdp2015": ["CSO, National Income and Expenditure 2016 FAQ", "https://www.cso.ie/en/media/csoie/methods/nationalincomeandexpenditureannualresults/NIE_2016_FAQS.pdf"],
    "gdp2023": ["CSO, Annual National Accounts 2023", "https://www.cso.ie/en/csolatestnews/pressreleases/2024pressreleases/pressstatementannualnationalaccountsresultsforyear2023ana2023updatedquarterlynationalaccountsandinternationalaccountsforquarter12024"],
    "elective": ["Minister for Health, Dáil answer, 30 July 2020", "https://www.oireachtas.ie/en/debates/question/2020-07-30/1111/"],
    "ecb": ["ECB, key interest rates", "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html"],
    "energy": ["CSO, Consumer Price Index, October 2022", "https://www.cso.ie/en/releasesandpublications/ep/p-cpi/consumerpriceindexoctober2022/"],
    "budget2011": ["Department of Finance, Tax Strategy Group paper on income tax", "https://assets.gov.ie/25804/008168af6a11491891d0ed1434a76f07.pdf"],
}


def _t(name: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED / f"{name}.csv").set_index("year")


def build() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}

    def add(chart: str, x, title: str, text: str, series: str | None = None, src: str | None = None) -> None:
        note = {"x": x, "title": title, "text": text}
        if series:
            note["series"] = series
        if src:
            note["src"] = SRC[src]
        out.setdefault(chart, []).append(note)

    def pc(a: float, b: float) -> float:
        return (b / a - 1) * 100

    # --- government income and spending
    acc = _t("gov_accounts") / 1000  # EUR billion
    cap = acc["exp_capital_transfers"]
    rev, exp = acc["revenue_total"], acc["expenditure_total"]
    add("c_gov", 2009, "The crash hits revenue",
        f"Government revenue fell from €{rev[2007]:.1f}bn in 2007 to €{rev[2010]:.1f}bn in 2010, down {-pc(rev[2007], rev[2010]):.0f}%, as the financial crisis took hold.",
        "Revenue per head")
    add("c_gov", 2010, "The bank bailout",
        f"Capital transfers jumped to €{cap[2010]:.1f}bn, against €{cap[2007]:.1f}bn in 2007. In 2010 the State issued €30.85bn of promissory notes (IOUs) to Anglo Irish Bank, Irish Nationwide and EBS, and EU rules required the full amount to be counted as spending that year, although it was to be paid over many years. Without capital transfers, spending in 2010 was €{exp[2010] - cap[2010]:.1f}bn rather than €{exp[2010]:.1f}bn.",
        "Spending per head", "promissory")
    add("c_gov", 2013, "Paying interest on the crisis debt",
        f"Interest on government debt rose from €{acc['exp_interest'][2007]:.1f}bn in 2007 to €{acc['exp_interest'][2013]:.1f}bn in 2013, while gross debt went from €{acc['gross_debt'][2007]:.0f}bn to €{acc['gross_debt'][2013]:.0f}bn.",
        "Interest per head")
    add("c_gov", 2020, "Covid-19 supports",
        f"Spending rose from €{exp[2019]:.1f}bn to €{exp[2020]:.1f}bn in one year. The CSO estimates €14.8bn of additional direct costs from Covid measures in 2020, including income supports, business supports and extra health spending.",
        "Spending per head", "covid_spend")
    add("c_gov", 2024, "The Apple tax ruling",
        f"Revenue jumped from €{rev[2023]:.1f}bn to €{rev[2024]:.1f}bn. More than half of the increase was a one-off receipt of over €14bn following the Court of Justice of the EU's ruling in the Apple state aid case, which is why the line drops back in 2025.",
        "Revenue per head", "apple")

    # --- corporation tax
    tax = _t("tax_composition")
    share = tax["corporation_tax"] / tax["taxes_total"] * 100
    ctb = tax["corporation_tax"] / 1000
    add("c_ct", 2015, "Receipts jump",
        f"Corporation tax went from {share[2014]:.1f}% to {share[2015]:.1f}% of all taxes. Revenue found receipts rose 49% that year, mainly from better trading conditions, especially for foreign-owned multinationals, plus more companies returning to paying tax as losses from the recession were used up.",
        "Corporation tax share", "ct2015")
    add("c_ct", 2022, "Pharma and tech manufacturing",
        f"Receipts rose from €{ctb[2021]:.1f}bn to €{ctb[2022]:.1f}bn. Revenue attributes 77% of that year's increase to manufacturing, chiefly pharmaceutical and ICT manufacturers.",
        "Corporation tax share", "ct2022")

    ct = pd.read_csv(ROOT / "data" / "curated" / "corporation_tax_concentration.csv").set_index("year")
    top, sh = ct["top10_companies_eur_m"] / 1000, ct["top10_share_reported_pct"]
    add("c_ct10", 2020, "Covid widened the gap",
        f"The 10 largest payers went from {sh[2019]:.0f}% to {sh[2020]:.0f}% of the tax in one year. They paid more (€{top[2019]:.1f}bn to €{top[2020]:.1f}bn) while payments from smaller companies, which were hit harder by the pandemic, fell.",
        "Share of net corporation tax paid by the 10 largest payers (%)", "ct2020")
    add("c_ctt", 2022, "The top 10 jump",
        f"Payments from the 10 largest payers rose from €{top[2021]:.1f}bn to €{top[2022]:.1f}bn in a year. Most of the overall increase in corporation tax in 2022 came from pharmaceutical and ICT manufacturing.",
        src="ct2022")
    f = ct["foreign_owned_mnc_eur_m"] / 1000
    add("c_cto", 2022, "Almost all foreign-owned",
        f"Tax from foreign-owned multinationals rose from €{f[2021]:.1f}bn to €{f[2022]:.1f}bn, while the total rose from €{ct['net_ct_total_eur_m'][2021] / 1000:.1f}bn to €{ct['net_ct_total_eur_m'][2022] / 1000:.1f}bn.",
        src="ct2022")

    # --- multinational value added
    g = _t("mne_gva")
    m, o = g["gva_mne_dominated_sectors"] / 1000, g["gva_other_sectors"] / 1000
    add("c_gva", 2015, "Balance sheets move to Ireland",
        f"Value added in multinational-dominated sectors went from €{m[2014]:.1f}bn to €{m[2015]:.1f}bn in one year. The CSO says the step was driven by relocations of entire balance sheets to Ireland, dominated by intellectual property.",
        src="gdp2015")
    add("c_gva", 2023, "Multinational output falls",
        f"Multinational-dominated sectors fell from €{m[2022]:.1f}bn to €{m[2023]:.1f}bn while all other sectors grew from €{o[2022]:.1f}bn to €{o[2023]:.1f}bn. In volume terms the CSO measured a 16.2% contraction, the first since 2013.",
        src="gdp2023")

    # --- costs
    add("c_costs", "electricity", "The 2022 energy shock",
        "Much of the rise in gas and electricity came in a short period. In the year to October 2022 alone, the CSO recorded electricity up 71.2% and gas up 93.3%.",
        src="energy")

    # --- housing
    a = _t("affordability_long")
    pr, comp = a["median_price_linked"], a["compensation_per_employee"]
    k = "Price / compensation per employee (1998 on, consistent)"
    add("c_p2e", 2007, "Peak of the bubble",
        f"A median home cost {a['price_to_compensation_per_employee'][2007]:.1f} years of average pay per employee, at an estimated median price of about €{pr[2007] / 1000:.0f}k.", k)
    add("c_p2e", 2013, "Bottom of the crash",
        f"Prices had fallen about {-pc(pr[2007], pr[2013]):.0f}% from 2007, while average pay per employee changed by {pc(comp[2007], comp[2013]):+.0f}%, so the ratio dropped to {a['price_to_compensation_per_employee'][2013]:.1f}. It has been climbing again since.", k)

    h = _t("housing")["rent_dublin_monthly"]
    e = _t("earnings")["avg_weekly_earnings"]
    med = _t("earnings_distribution")["p50"]
    add("c_rent_eur", 2011, "Rents bottom out",
        f"Average Dublin rent had fallen from €{h[2008]:,.0f} a month in 2008 to €{h[2011]:,.0f} after the crash.", "Dublin")
    add("c_rent_eur", 2025, "Still rising",
        f"Average Dublin rent rose from €{h[2020]:,.0f} a month in 2020 to €{h[2025]:,.0f} in 2025, up {pc(h[2020], h[2025]):.0f}%.", "Dublin")
    add("c_rent", 2019, "Rents outrun pay",
        f"Between 2011 and 2019 average Dublin rent rose {pc(h[2011], h[2019]):.0f}%, while average pay rose {pc(e[2011], e[2019]):.0f}% and median pay {pc(med[2011], med[2019]):.0f}%.", "Dublin, % of average pay")
    add("c_rent", 2025, "Why the two lines differ",
        f"From 2020 to 2025 Dublin rent rose {pc(h[2020], h[2025]):.0f}%. Average pay rose {pc(e[2020], e[2025]):.0f}%, so rent as a share of average pay looks flat. Median pay rose only {pc(med[2020], med[2025]):.0f}%, so as a share of median pay rent went from {h[2020] * 1200 / med[2020]:.0f}% to {h[2025] * 1200 / med[2025]:.0f}%. 2020 is an unusual base year because of Covid: from 2019, rent rose {pc(h[2019], h[2025]):.0f}% and median pay {pc(med[2019], med[2025]):.0f}%.", "Dublin, % of median pay")

    r = a["mortgage_rate_pct"]
    pay = a["payment_pct_of_compensation"]
    mk = "% of compensation per employee"
    add("c_mort", 2009, "Prices and rates fell together",
        f"The repayment dropped from {pay[2008]:.0f}% to {pay[2009]:.0f}% of pay. House prices were falling, and the variable mortgage rate fell from {r[2008]:.1f}% to {r[2009]:.1f}% as the ECB cut its main rate to 1% by May 2009.", mk, "ecb")
    add("c_mort", 2023, "Interest rates jump",
        f"The ECB raised its main rate from 0% in July 2022 to 4.5% by September 2023. The average variable mortgage rate went from {r[2021]:.1f}% in 2021 to {r[2023]:.1f}% in 2023, pushing the repayment from {pay[2021]:.0f}% to {pay[2023]:.0f}% of pay.", mk, "ecb")

    # --- waiting lists
    wl = pd.read_csv(PROCESSED / "waiting_lists_annual.csv")
    ip = wl[wl["list"] == "IPDC"].set_index("year")["pct_over_12m"]
    op = wl[wl["list"] == "OP"].set_index("year")["pct_over_12m"]
    wk = "Waiting over 12 months (% of list)"
    add("c_wip", 2016, "Long waits double",
        f"The share waiting over a year went from {ip[2015]:.0f}% to {ip[2016]:.0f}% in one year. We have not found a source that establishes why, so no explanation is offered here.", wk)
    add("c_wip", 2020, "Covid-19",
        f"The share waiting over a year jumped from {ip[2019]:.0f}% to {ip[2020]:.0f}%. The HSE paused most elective (non-urgent) hospital care from the end of March 2020.", wk, "elective")
    add("c_wop", 2020, "Covid-19",
        f"The share of outpatients waiting over a year jumped from {op[2019]:.0f}% to {op[2020]:.0f}% after the HSE paused most elective scheduled care from the end of March 2020.", wk, "elective")

    # --- poverty
    pn = _t("poverty_national")["enforced_deprivation_rate"]
    un = _t("population_structure")["unemployment_rate_pct"]
    add("c_pov", 2013, "Deprivation doubles after the crash",
        f"The share of people going without basic essentials rose from {pn[2007]:.0f}% in 2007 to {pn[2013]:.0f}% in 2013. Over much the same years unemployment rose from {un[2007]:.1f}% to {un[2012]:.1f}% (2012).", "Enforced deprivation (CSO)")
    add("c_pov", 2003, "Change of survey",
        "Figures to 2001 come from the European Community Household Panel and figures from 2003 from EU-SILC. There is no 2002 figure, and movements across the gap may partly reflect the change of survey.", "At risk of poverty (Eurostat, ECHP/SILC)")
    pt = pd.read_csv(PROCESSED / "poverty_by_tenure.csv")
    rent = pt[pt["tenure"] != "Owner-occupied"].set_index("year")["arop_rate"]
    add("c_ten", 2008, "A sharp one-year fall",
        f"The rate for renters fell from {rent[2007]:.1f}% to {rent[2008]:.1f}% in a single year. We have not established why. It is a relative measure from a sample survey, so it can move when median income or the mix of people renting changes. Treat this step with caution.", "Rented or rent free")

    # --- welfare
    w = _t("welfare_rates")
    ja = w["jobseekers_allowance_lt"]
    cpi = w["cpi_index_1998"]
    add("c_welf", 2011, "The dole is cut",
        f"Jobseeker's Allowance was reduced from €{ja[2009]:.2f} a week in 2009 to €{ja[2010]:.2f} in 2010 and €{ja[2011]:.2f} in 2011, a cut of {-pc(ja[2009], ja[2011]):.0f}%. It did not rise again until 2017.", "Jobseeker's Allowance (26+)")
    add("c_welf", 2023, "Inflation returns",
        f"Consumer prices rose {pc(cpi[2021], cpi[2023]):.0f}% between 2021 and 2023. Over the same two years Jobseeker's Allowance rose {pc(ja[2021], ja[2023]):.0f}%.", "Consumer prices (CPI)")
    ws = w["jobseekers_allowance_lt_pct_of_avg_weekly_compensation"]
    add("c_wshare", 2009, "Peak relative to pay",
        f"The payment rose {pc(ja[2008], ja[2009]):.0f}% in 2009 while average pay was flat, taking it to {ws[2009]:.1f}% of average weekly pay. Cuts to the rate and later pay growth brought it back down.", "Jobseeker's Allowance as % of average weekly pay")

    # --- peers
    peers = pd.read_csv(PROCESSED / "peers.csv")
    ie = peers[peers["country"] == "Ireland"].set_index("year")
    c = ie["household_consumption_pps_per_head"]
    add("p_cons", 2009, "The crash", f"Household consumption per head fell {-pc(c[2008], c[2009]):.0f}% in one year.", "Ireland")
    add("p_cons", 2020, "Covid-19", f"Household consumption per head fell {-pc(c[2019], c[2020]):.0f}% in the first year of the pandemic, when much of the economy was closed for long periods, then rebounded.", "Ireland")
    pl = ie["price_level_household_consumption_eu27_100"]
    add("p_price", 2010, "Prices fell back after the crash", f"Ireland's price level dropped from {pl[2008]:.0f} to {pl[2010]:.0f} (EU27 = 100). Irish consumer prices fell outright in 2009. The gap widened again afterwards.", "Ireland")
    ar = ie["arop_rate_pct"]
    add("p_arop", 2003, "Change of survey", f"Irish figures to 2001 and from 2003 come from different surveys, with no figure for 2002. The later fall, from {ar[2005]:.1f}% in 2005 to {ar[2025]:.1f}% in 2025, is measured on the newer survey.", "Ireland")
    inc = ie["median_equiv_income_pps"]
    add("p_inc", 2012, "Incomes fell after the crash", f"Median income fell {-pc(inc[2008], inc[2012]):.0f}% between 2008 and 2012, and did not clearly pass its 2008 level again until 2018.", "Ireland")

    # --- tax journey
    j = pd.read_csv(PROCESSED / "tax_journey.csv")
    d = j[j["scenario"] == "real_100000"].set_index("year")["direct_tax_pct_gross"]
    add("c_journey", 2009, "Emergency levies", f"An income levy was introduced and the health levy was doubled during 2009. Direct tax on this salary rose from {d[2008]:.1f}% of gross in 2008 to {d[2009]:.1f}%.", "Income tax, USC and PRSI (% of salary)", "budget2011")
    add("c_journey", 2011, "USC and Budget 2011", f"The Universal Social Charge replaced the income and health levies, tax credits and the standard rate band were cut by about 10%, and the PRSI ceiling was abolished. Direct tax on this salary reached {d[2011]:.1f}% of gross.", "Income tax, USC and PRSI (% of salary)", "budget2011")

    for notes in out.values():
        notes.sort(key=lambda n: (isinstance(n["x"], str), n["x"]))
    return out
