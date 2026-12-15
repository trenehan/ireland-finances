"""Tests for the gap-filling tables (house prices, mortgage rates, ESB supply, waiting lists, Eurostat cross-check)."""
from pathlib import Path

import pandas as pd
import pytest

from irefin import taxengine as te

P = Path(__file__).resolve().parents[1] / "data" / "processed"


def load(name):
    return pd.read_csv(P / f"{name}.csv")


def test_house_prices_long_continuity_and_provenance():
    h = load("house_prices_long").set_index("year")
    assert list(h.index) == list(range(1995, 2026)) and h["median_price_linked"].notna().all()
    assert set(h["price_source"]) == {
        "HSA06 growth, anchored to 2005 RPPI back-cast level",
        "RPPI back-cast from 2010 median (phase 3)",
        "CSO market-based median (HPM03)",
    }
    # pre-2005 values keep the CSO average-price GROWTH exactly (a constant factor of the HSA06 series)
    pre = h.loc[1995:2004]
    f = pre["median_price_linked"] / pre["avg_second_hand_national"]
    assert f.max() / f.min() == pytest.approx(1.0, abs=1e-9)
    assert abs(h.loc[2005, "median_price_linked"] / h.loc[2004, "median_price_linked"] - 1) < 0.15  # no artificial jump at the anchor
    # why HSA06 cannot be linked on the 2010-2016 overlap: the ratio to the market median is unstable
    assert h["overlap_ratio_2010_2016_max"].iloc[0] / h["overlap_ratio_2010_2016_min"].iloc[0] > 1.25
    assert h.loc[2007, "median_price_linked"] > h.loc[2012, "median_price_linked"]  # boom then crash


def test_mortgage_rates_complete_and_sources_agree():
    m = load("mortgage_rates").set_index("year")
    assert m["mortgage_rate_pct"].loc[1995:2023].notna().all()
    both = m.loc[2003:2007].dropna(subset=["rate_bsoc_pct", "rate_cbi_variable_pct"])
    assert ((both["rate_bsoc_pct"] - both["rate_cbi_variable_pct"]).abs() < 0.6).all()  # two sources agree on the overlap
    assert m["mortgage_rate_pct"].between(1, 12).all()


def test_esb_connections_match_source_values_and_are_flagged_non_comparable():
    s = load("housing_supply_long").set_index("year")
    assert s.loc[1995, "esb_connections_total"] == 30575 and s.loc[2007, "esb_connections_total"] == 78027  # as printed by the Dept of Housing
    assert s.loc[2012, "esb_over_cso_completions"] > 1.3  # ESB counts include voids/demountables: not comparable with CSO completions


def test_affordability_long_formulae():
    a = load("affordability_long").set_index("year")
    assert a.index.min() == 1996
    r, n = a.loc[2015, "mortgage_rate_pct"] / 1200, 360
    pay = 0.9 * a.loc[2015, "median_price_linked"] * r / (1 - (1 + r) ** -n)
    assert a.loc[2015, "monthly_payment_90ltv_30y"] == pytest.approx(pay)
    assert a.loc[2015, "payment_pct_of_compensation"] == pytest.approx(pay * 12 / a.loc[2015, "compensation_per_employee"] * 100)
    # the consistent earnings series shows 2007 above 2025 (prices relative to pay peaked before the crash)
    assert a.loc[2007, "price_to_compensation_per_employee"] > a.loc[2025, "price_to_compensation_per_employee"]


def test_waiting_lists_structure_and_continuity():
    m = load("waiting_lists_monthly")
    assert set(m["list"]) == {"IPDC", "OP"} and not m.duplicated(["list", "date"]).any()
    assert (m["over_18m"] <= m["over_12m"]).all() and (m["over_12m"] <= m["total"]).all()
    for lst, lo, hi in (("IPDC", 40_000, 150_000), ("OP", 300_000, 900_000)):
        t = m[m["list"] == lst]["total"]
        assert t.between(lo, hi).all(), lst
    # file layout changes in 2021 (rows by specialty to columns by hospital): totals must be continuous across it
    i = m[m["list"] == "IPDC"].set_index("date")["total"].sort_index()
    mar, apr = i.loc["2021-03-25"], i[i.index > "2021-03-25"].iloc[0]
    assert abs(apr / mar - 1) < 0.08
    a = load("waiting_lists_annual")
    assert a[a["list"] == "IPDC"]["year"].min() == 2014 and a[a["list"] == "OP"]["year"].min() == 2018
    assert a["per_1000_population"].notna().all()


def test_engine_reconciles_to_eurostat_net_earnings():
    x = load("engine_crosscheck")
    ok = x[x["year"].between(2012, 2023)]
    assert (ok["deduction_diff_pct_of_gross"].abs() < 0.001).all()  # exact at every earnings level, 2012-2023
    assert set(ok["case"]) == {"P1_AW50", "P1_AW67", "P1_AW100", "P1_AW125", "P1_AW167"}
    # 2001-2011: levies and PRSI were derived from this same Eurostat data, so this is a consistency check of the model
    # structure; the tolerance reflects the PRSI ceiling (only visible at 125% and 167% of average earnings)
    mid = x[x["year"].between(2001, 2011)]
    tol = {"P1_AW50": 5, "P1_AW67": 5, "P1_AW100": 5, "P1_AW125": 40, "P1_AW167": 150}
    for case, g in mid.groupby("case"):
        assert g["deduction_diff_eur"].abs().max() <= tol[case], (case, g["deduction_diff_eur"].abs().max())
    late = x[x["year"] >= 2024]
    assert late["deduction_diff_pct_of_gross"].between(0, 3.6).all()  # rent tax credit (EUR750/1,000) and PRSI rate not modelled
    # the unexplained part for the average earner is small and is the rent tax credit, as documented
    aw = late[late["case"] == "P1_AW100"].set_index("year")
    assert 600 < aw.loc[2024, "deduction_diff_eur"] < 800 and 900 < aw.loc[2025, "deduction_diff_eur"] < 1100


def test_2012_prsi_exemption_is_modelled():
    rules = te.load_rules()
    r = rules.loc[2012]
    assert r["prsi_exempt_first_weekly"] == 127
    assert te.prsi(42_517.44, r) == pytest.approx((42_517.44 - 127 * 52) * 0.04)
    assert pd.isna(rules.loc[2013, "prsi_exempt_first_weekly"])


def test_eurostat_net_earnings_internal_consistency_before_2024():
    n = load("net_earnings_eurostat")
    n = n[n["year"] <= 2023]
    d = (n["gross"] - n["tax"] - n["social_security"] + n["family_allowances"].fillna(0) - n["net"]).abs()
    assert (d < 5).all()


def test_mne_gva_table_adds_up_and_matches_known_points():
    g = load("mne_gva").set_index("year")
    assert g.index.min() == 1995 and g.index.max() == 2025
    d = (g["gva_all_sectors"] - g["gva_mne_dominated_sectors"] - g["gva_other_sectors"]).abs()
    assert (d <= 3).all()  # CSO rounding
    assert g.loc[2013, "gva_mne_dominated_sectors"] == pytest.approx(39558) and g.loc[2025, "gva_all_sectors"] == pytest.approx(573444)
    assert 22 < g.loc[2013, "mne_dominated_share_pct"] < 25 and 48 < g.loc[2025, "mne_dominated_share_pct"] < 51
    # the step in 2015 is visible in this CSO series too: the multinational-dominated sectors more than doubled in one year
    assert g.loc[2015, "gva_mne_dominated_sectors"] / g.loc[2014, "gva_mne_dominated_sectors"] > 2
