"""Tests for the scorecard, peer comparison and the static report (run after phase 7 builds)."""
import json
import re
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parents[1] / "data" / "processed"
REPORT = Path(__file__).resolve().parents[1] / "docs" / "index.html"
VERDICTS = {"supported", "not supported", "mixed", "inconclusive"}


def load(name):
    return pd.read_csv(P / f"{name}.csv")


def test_scorecard_rows_are_complete_and_pre_registered():
    s = load("scorecard").fillna("")
    assert list(s["id"]) == ["H1", "H2a", "H2b", "H3", "H4", "H5", "H6", "H7", "H8", "S1", "Q1"]
    assert set(s["verdict"]) <= VERDICTS
    for col in ["criterion", "evidence"]:
        assert (s[col].str.len() > 40).all(), col
    assert (s["would_change"].str.len() > 20).all()
    # every table a test says it used exists in data/processed
    for names in s["data"]:
        for name in [n.strip() for n in names.split(",")]:
            assert (P / f"{name}.csv").exists(), name
    # every criterion states how a verdict is reached (written before the numbers were looked at)
    assert s["criterion"].str.contains(r"[Ss]upported|[Cc]annot|Descriptive").all()


def test_scorecard_numbers_trace_to_processed_tables():
    s = load("scorecard").set_index("id")
    na, pop, cpi = load("national_accounts").set_index("year"), load("population_migration").set_index("year"), load("cpi").set_index("year")["cpi_avg"]
    k = cpi.loc[2025] / cpi
    gdp_pc = na["gdp"] / pop["population_thousands"] * k
    mult = gdp_pc.loc[2025] / gdp_pc.loc[1995]
    assert f"GDP per head {mult:.2f}x" in s.loc["H1", "evidence"]
    ct = load("tax_composition").set_index("year")
    share = ct["corporation_tax"] / ct["taxes_total"] * 100
    assert f"{share.loc[2025]:.1f}% in 2025" in s.loc["H7", "evidence"]


def test_verdict_rules_reproduce_from_the_evidence():
    s = load("scorecard").set_index("id")
    # H1: ratio of GDP growth to consumption growth, rule: >=1.5 supported
    m = re.search(r"GDP grew ([\d.]+) times", s.loc["H1", "evidence"])
    assert (float(m.group(1)) >= 1.5) == (s.loc["H1", "verdict"] == "supported")
    # H6: 'N of 5 worsened' with rule: >=half supported, none not supported, else mixed
    n = int(re.search(r"(\d+) of 5 worsened", s.loc["H6", "evidence"]).group(1))
    expected = "supported" if n >= 2.5 else "not supported" if n == 0 else "mixed"
    assert s.loc["H6", "verdict"] == expected
    # H2b can never be decided with only three wealth waves
    assert s.loc["H2b", "verdict"] == "inconclusive"


def test_scorecard_json_matches_csv():
    rows = json.loads((P / "scorecard.json").read_text(encoding="utf-8"))
    s = load("scorecard")
    assert [r["id"] for r in rows] == list(s["id"]) and [r["verdict"] for r in rows] == list(s["verdict"])


def test_peers_table():
    p = load("peers")
    assert {"Ireland", "Denmark", "Netherlands", "Finland", "Austria", "Germany", "Sweden"} <= set(p["country"])
    ie = p[p["country"] == "Ireland"].set_index("year")
    # known structural facts: Ireland's price level rose from below to above the EU average
    assert ie.loc[1995, "price_level_household_consumption_eu27_100"] < 100 < ie.loc[2024, "price_level_household_consumption_eu27_100"]
    assert ie.loc[1995, "household_consumption_pps_per_head"] == pd.Series([ie.loc[1995, "household_consumption_pps_per_head"]]).iloc[0]
    lvl = load("peers_level_household_consumption_pps_per_head")
    assert lvl["is_eu27_member"].any() and (lvl[lvl["is_eu27_member"]]["ratio_to_ireland_1995"] > 1).all()


def test_report_is_built_from_data_and_complete():
    html = REPORT.read_text(encoding="utf-8")
    assert "__DATA__" not in html and "const D = {" in html
    m = re.search(r"const D = (\{.*?\});\nconst css", html, re.S)
    d = json.loads(m.group(1))
    assert {r["id"] for r in d["scorecard"]} == set(load("scorecard")["id"])
    assert d["journey"]["years"] == list(range(2001, 2026))
    # stacked bar adds up to the salary in every year
    j = d["journey"]
    for i in range(len(j["years"])):
        tot = j["left_after_vat"][i] + j["vat_estimate"][i] + j["income_tax"][i] + j["usc"][i] + j["prsi"][i]
        assert abs(tot - 100_000) < 5, (j["years"][i], tot)
    assert html.count("<canvas") == 23
    assert "cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1" in html  # pinned library version


def test_published_pages_have_sources_footer_and_description():
    for name in ("index.html", "tool.html"):
        html = (REPORT.parent / name).read_text(encoding="utf-8")
        assert "About this page" in html and "not tax, legal or financial advice" in html
        assert '<meta name="description"' in html and "github.com/trenehan/ireland-finances" in html


def test_graph_one_callouts_and_explanations_are_computed_and_sourced():
    html = REPORT.read_text(encoding="utf-8")
    d = json.loads(re.search(r"const D = (\{.*?\});\nconst css", html, re.S).group(1))
    items = d["callouts"]["items"]
    assert [c["n"] for c in items] == [1, 2, 3] and {c["type"] for c in items} == {"band", "point", "range"}
    ex = " ".join(d["callouts"]["explain"])
    assert "cso.ie/en/media/csoie/newsevents/documents/IrelandEconomicGrowthFigures.pdf" in ex and "NIE_2016_FAQS.pdf" in ex
    assert "26.3%" in ex and "relocations of entire balance sheets" in ex
    g = pd.read_csv(P / "mne_gva.csv").set_index("year")
    mult = g.loc[2025, "gva_mne_dominated_sectors"] / g.loc[2013, "gva_mne_dominated_sectors"]
    assert f"grew {mult:.1f} times" in ex  # the number in the text is the number in the data
    assert d["gva"]["years"] == list(range(2013, 2026)) and html.count("c_gva") >= 2


def test_chart_notes_all_anchor_to_a_real_chart_and_year():
    html = REPORT.read_text(encoding="utf-8")
    d = json.loads(re.search(r"const D = (\{.*?\});\nconst css", html, re.S).group(1))
    notes = d["notes"]
    for canvas in notes:
        assert f'<canvas id="{canvas}"' in html, canvas
    # line charts: the named series must exist and contain the anchored year
    lines = {
        "c_gov": d["gov"], "c_ct": {"Corporation tax share": d["ct_share"]}, "c_ct10": d["ct_top10_share"],
        "c_p2e": d["afford_long"], "c_rent": d["rent_pct"], "c_rent_eur": d["rent_eur"], "c_mort": d["mortgage_payment"],
        "c_wip": d["wait_ipdc"], "c_wop": d["wait_op"], "c_pov": d["poverty"], "c_ten": d["arop_tenure"],
        "c_welf": d["welfare"], "c_wshare": d["welfare_share"],
        "p_cons": d["peers"]["household_consumption_pps_per_head"], "p_price": d["peers"]["price_level_household_consumption_eu27_100"],
        "p_arop": d["peers"]["arop_rate_pct"], "p_inc": d["peers"]["median_equiv_income_pps"],
        "c_journey": {"Income tax, USC and PRSI (% of salary)": [[y] for y in d["journey"]["years"]]},
    }
    bars = {
        "c_ctt": d["ct_tiers"]["years"], "c_cto": d["ct_ownership"]["years"], "c_gva": d["gva"]["years"],
        "c_costs": [r[0] for r in d["costs_vs_wages"]],
    }
    assert set(notes) == set(lines) | set(bars)
    for canvas, series in lines.items():
        for n in notes[canvas]:
            assert n["x"] in [p[0] for p in series[n["series"]]], (canvas, n["title"])
    for canvas, labels in bars.items():
        for n in notes[canvas]:
            assert n["x"] in labels, (canvas, n["title"])


def test_the_2010_spike_is_explained_and_sourced():
    from irefin import chart_notes

    note = next(n for n in chart_notes.build()["c_gov"] if n["x"] == 2010)
    a = pd.read_csv(P / "gov_accounts.csv").set_index("year")
    assert f"{a.loc[2010, 'exp_capital_transfers'] / 1000:.1f}bn" in note["text"]
    assert "30.85bn" in note["text"] and "oireachtas.ie" in note["src"][1]


def test_flow_diagram_data_adds_up_for_every_salary_and_year():
    html = REPORT.read_text(encoding="utf-8")
    assert "__FLOW_JS__" not in html and 'id="flow"' in html
    f = json.loads(re.search(r"const D = (\{.*?\});\nconst css", html, re.S).group(1))["flow"]
    assert f["years"] == list(range(2001, 2026)) and set(f["salaries"]) == {"30000", "50000", "100000", "150000"}
    for sal, by_year in f["salaries"].items():
        for y, parts in by_year.items():
            assert abs(sum(parts) - int(sal)) < 2, (sal, y)  # taxes + what you keep = the salary
            assert min(parts) >= 0, (sal, y)
    for y, shares in f["shares"].items():
        assert abs(sum(shares) - 100) < 0.05, y
    bailout = f["functions"].index("Economic affairs")
    assert f["shares"]["2010"][bailout] > 2 * f["shares"]["2009"][bailout]  # what the 2010 message in the diagram says


def test_every_spending_area_has_a_breakdown_that_adds_up_in_every_year():
    html = REPORT.read_text(encoding="utf-8")
    f = json.loads(re.search(r"const D = (\{.*?\});\nconst css", html, re.S).group(1))["flow"]
    assert len(f["breakdowns"]) == len(f["functions"]) == 10
    for name, b in zip(f["functions"], f["breakdowns"]):
        assert set(b["shares"]) == {str(y) for y in f["years"]}, name
        for y, shares in b["shares"].items():
            assert len(shares) == len(b["names"]), (name, y)
            assert abs(sum(shares) - 100) < 0.6, (name, y, sum(shares))
    sp = f["breakdowns"][f["functions"].index("Social protection")]
    assert sp["names"][0] == "Pensions and supports for older people"


def test_tax_section_is_first_and_sections_are_numbered_in_order():
    html = REPORT.read_text(encoding="utf-8")
    heads = re.findall(r"<h2[^>]*>(\d+)\. ([^<]+)</h2>", html)
    assert [int(n) for n, _ in heads] == list(range(1, 12))
    assert heads[0][1].startswith("Where one person") and heads[9][1] == "Conclusions"


def test_conclusions_wording_still_matches_the_data():
    """The conclusions say things rose or fell; fail loudly if a data refresh makes that untrue."""
    from irefin import conclusions

    c = conclusions.build()
    f = c["facts"]
    assert len(c["findings"]) == 8 and all("{" not in x["text"] and "nan" not in x["text"].split() for x in c["findings"])
    assert f["gdp_x"] > f["cons_x"] > 1 and f["median_x"] > 1 and f["gini_2025"] < f["gini_2003"] and f["median_pay_real_pct"] > 0
    assert f["home_2013"] < f["home_1998"] < f["home_2025"] < f["home_2007"]
    assert f["rent_median_2025"] > f["rent_median_2011"] and f["renter"] > f["owner"]
    assert min(f["health_insurance"], f["gas"], f["electricity"]) > 1 > max(f["food"], f["childcare"])
    assert f["health_x"] > 1 and f["beds_to"] < f["beds_from"] and f["ip_to"] > f["ip_from"] and f["op_to"] > f["op_from"]
    assert f["arop_2025"] < f["arop_2006"] and f["dep_2025"] >= f["dep_2006"]
    assert f["tax_2025"] > f["tax_2008"] and f["ct_2025"] > f["ct_2014"]


def test_header_and_navigation_cover_every_section():
    html = REPORT.read_text(encoding="utf-8")
    assert 'class="nav"' in html and 'id="hero_art"' in html and 'href="#conclusions"' in html
    names = re.search(r"const names = \[(.*?)\];", html).group(1)
    assert len(re.findall(r"'[^']+'", names)) == len(re.findall(r"<h2[^>]*>\d+\.", html)), "one nav label per section"
