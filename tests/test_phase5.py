"""Validation checks on the processed Phase 5 datasets (run after `python -m irefin.phase5`)."""
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parents[1] / "data" / "processed"


def load(name):
    return pd.read_csv(P / f"{name}.csv")


def test_population_structure():
    p = load("population_structure").set_index("year")
    assert p.index.min() == 1995 and p.index.max() == 2026
    assert p["age_65_plus_pct"].between(8, 20).all() and p["age_0_14_pct"].between(15, 30).all()
    assert p["employed_per_100_population"].dropna().between(35, 60).all()
    u = p["unemployment_rate_pct"]
    assert u.loc[:2025].notna().all()  # 2026 (population only) has no labour-force estimate yet
    assert u.loc[2012] > 12 and u.loc[2000] < 6  # known history: crash and the Celtic Tiger
    assert set(p["unemployment_source"]) == {"CSO LRA03 (SUR)", "Eurostat une_rt_a"}


def test_housing_capacity():
    h = load("housing_capacity").set_index("year")
    c = h[h["is_census_year"]]
    assert list(c.index) == [1996, 2002, 2006, 2011, 2016, 2022]
    assert c["housing_stock"].is_monotonic_increasing
    assert (c["vacant_dwellings"] < c["housing_stock"]).all()
    assert c["persons_per_dwelling_census"].between(2, 3.2).all()
    comp = h["new_dwelling_completions"].dropna()
    assert comp.index.min() == 2012 and comp.min() < 6000 and comp.max() > 30000


def test_health_capacity_acute_beds_continuous_across_sources():
    h = load("health_capacity").set_index("year")
    b = h["acute_hospital_beds_per_100k"]
    assert b.loc[:2024].notna().all() and b.dropna().between(200, 350).all()  # 2025 not published yet
    # the two Eurostat tables were spliced at 2009: no artificial jump
    assert abs(b.loc[2009] / b.loc[2008] - 1) < 0.1
    assert h.loc[2024, "life_expectancy_at_birth"] > h.loc[1995, "life_expectancy_at_birth"] + 4
    assert h["doctors_per_100k"].dropna().index.min() >= 2000  # availability limit documented


def test_education_outcomes():
    e = load("education_outcomes").set_index("year")
    assert e["pupils_per_class_primary"].dropna().between(15, 30).all()
    assert e.loc[2025, "early_school_leavers_pct"] < e.loc[1995, "early_school_leavers_pct"]
    assert e.loc[2025, "tertiary_attainment_25_34_pct"] > e.loc[1995, "tertiary_attainment_25_34_pct"]


def test_social_protection_identity_and_investment_history():
    s = load("social_protection_outcomes").set_index("year")
    d = (s["arop_before_transfers_pct"] - s["arop_after_transfers_pct"] - s["poverty_reduction_pp"]).abs()
    assert (d.dropna() < 1e-9).all()  # 2002 is missing in Eurostat (ECHP to EU-SILC changeover)
    assert (s["arop_before_transfers_pct"].dropna() >= s["arop_after_transfers_pct"].dropna()).all()
    assert s.loc[2012, "gov_investment_real_per_head"] < 0.5 * s.loc[2007, "gov_investment_real_per_head"]  # post-crash cut


def test_spending_vs_outcomes_tidy():
    t = load("spending_vs_outcomes")
    assert set(t["kind"]) == {"spend", "capacity", "outcome"}
    assert set(t["domain"]) == {"health", "education", "housing", "social_protection"}
    assert t["value"].notna().all()
    assert not t.duplicated(["domain", "measure", "year"]).any()


def test_ecb_era_poverty_now_covers_1995():
    # Phase 4 table extended once Eurostat's ECHP-era data (1995-2001) was found
    a = load("poverty_by_age")
    t = a[a["age"] == "Total"].set_index("year")["arop_rate"]
    assert t.loc[1995] > 15 and t.index.min() == 1995
