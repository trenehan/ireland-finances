"""Validation checks on the processed Phase 4 datasets (run after `python -m irefin.phase4`)."""
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parents[1] / "data" / "processed"


def load(name):
    return pd.read_csv(P / f"{name}.csv")


def test_poverty_national_range_and_methods():
    p = load("poverty_national").set_index("year")
    assert p.index.min() == 2006 and p.index.max() == 2025
    assert p["arop_rate"].between(5, 25).all()
    assert (p["consistent_poverty_rate"] < p["arop_rate"] + 5).all()
    assert (p["consistent_poverty_rate"].between(1, 12)).all()
    # derived pre-2020 figures vs CSO's own 2020+ must be same order of magnitude at the join
    assert abs(p.loc[2019, "arop_rate"] - p.loc[2020, "arop_rate"]) < 3


def test_derived_national_arop_close_to_eurostat():
    # CSO uses the national equivalence scale, Eurostat the modified OECD scale: allow 3pp
    p = load("poverty_national").set_index("year")["arop_rate"]
    eu = load("poverty_by_age")
    eu = eu[eu["age"] == "Total"].set_index("year")["arop_rate"]
    d = (p - eu.reindex(p.index)).abs().dropna()
    assert len(d) >= 15 and (d < 3).all(), d[d >= 3]


def test_renters_worse_off_than_owners_in_every_year():
    t = load("poverty_by_tenure")
    w = t.pivot(index="year", columns="tenure", values="arop_rate")
    assert (w["Rented or rent free"] > w["Owner-occupied"]).all()  # data check, not an assumption


def test_inequality_series():
    i = load("inequality").set_index("year")
    assert i["gini_disposable_eurostat"].between(20, 40).all()
    assert i["s80_s20_eurostat"].between(3, 6).all()
    c = i.dropna(subset=["gini_market_income_cso_2020plus"])
    # redistribution: market-income Gini above disposable-income Gini (by definition of the tax-welfare system)
    assert (c["gini_market_income_cso_2020plus"] > c["gini_disposable_income_cso_2020plus"]).all()
    # CSO and Eurostat disposable Gini should be within ~2 points
    d = (c["gini_disposable_income_cso_2020plus"] - c["gini_disposable_eurostat"]).abs()
    assert (d < 2).all(), d


def test_earnings_percentiles_ordered():
    e = load("earnings_distribution")
    assert (e["p10"] < e["p25"]).all() and (e["p25"] < e["p50"]).all() and (e["p50"] < e["p75"]).all() and (e["p75"] < e["p90"]).all() and (e["p90"] < e["p95"]).all()
    assert list(e["year"]) == list(range(2011, 2026))


def test_tax_concentration_shares_valid():
    t = load("tax_concentration").set_index("year")
    assert t["income_tax_share_paid_by_100k_plus_pct"].between(0, 100).all()
    # paying a much larger share of tax than their share of taxpayers (progressive structure)
    assert (t["income_tax_share_paid_by_100k_plus_pct"] > 3 * t["income_tax_cases_share_100k_plus_pct"]).all()
    ct = t.dropna(subset=["corp_tax_share_from_net_income_over_10m_pct"])
    assert ct.index.min() == 2011 and ct.index.max() == 2017  # pre-2011 not published
    assert (ct["corp_tax_share_from_net_income_over_1m_pct"] >= ct["corp_tax_share_from_net_income_over_10m_pct"]).all()


def test_factor_shares_add_up():
    f = load("factor_shares").set_index("year")
    assert list(f.index) == list(range(1995, 2026))
    parts = (
        f["employee_compensation_eur_m"] + f["independent_traders_eur_m"] + f["household_property_income_net_eur_m"]
        + f["undistributed_company_profits_eur_m"] + f["government_income_eur_m"] + f["statistical_discrepancy_eur_m"]
    )
    assert ((parts - f["nnp_factor_cost_eur_m"]).abs() / f["nnp_factor_cost_eur_m"] < 0.005).all()


def test_wealth_has_all_waves_and_deciles():
    w = load("wealth")
    assert set(w["year"]) == {2018, 2020, 2023}
    d = w[(w["kind"] == "net_wealth_decile") & (w["stat"] == "Median net wealth") & (w["year"] == 2023)]
    d = d[d["group"] != "All deciles"].copy()
    d["n"] = d["group"].str.extract(r"(\d+)")[0].astype(int)
    assert d.sort_values("n")["value"].is_monotonic_increasing
