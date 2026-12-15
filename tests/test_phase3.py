"""Validation checks on the processed Phase 3 datasets (run after `python -m irefin.phase3`)."""
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parents[1] / "data" / "processed"


def load(name):
    return pd.read_csv(P / f"{name}.csv")


def test_cpi_groups_consistent_with_headline_cpi():
    g = load("cpi_groups").set_index("year")
    assert list(g.index) == list(range(1997, 2026))
    h = load("cpi").set_index("year")["cpi_avg"]
    rel = ((g["all_items"] - h.reindex(g.index)).abs() / h.reindex(g.index))
    assert (rel < 0.01).all(), rel[rel >= 0.01]


def test_cpi_detail_rebased_and_complete():
    d = load("cpi_detail").set_index("year")
    assert list(d.index) == list(range(2003, 2026))
    rel_cols = [c for c in d.columns if c.endswith("_rel")]
    assert len(rel_cols) == 15
    assert ((d.loc[2003, rel_cols] - 100).abs() < 1e-6).all()
    assert d[rel_cols].notna().all().all()
    # known pattern: health insurance and electricity rose much faster than prices overall
    assert d.loc[2025, "health_insurance_rel"] > 200
    assert d.loc[2025, "electricity_rel"] > 150


def test_household_income_identities_and_break_flag():
    h = load("household_income").set_index("year")
    s = h.dropna(subset=["arop60_threshold"])
    assert s.index.min() == 2005 and s.index.max() == 2025
    assert ((s["median_equiv_disp_income"] * 0.6 - s["arop60_threshold"]).abs() < 1e-6).all()
    assert h["silc_break"].fillna(False).astype(bool).loc[2020]
    assert abs(h.loc[2025, "median_equiv_disp_income"] - h.loc[2025, "median_equiv_disp_income_real_2025"]) < 1e-6
    assert h["median_equiv_disp_income_real_2025"].dropna().between(15000, 40000).all()
    assert h["gndi_per_head_real_2025"].between(15000, 100000).all()


def test_housing_estimates_flagged_and_plausible():
    h = load("housing").set_index("year")
    assert h.loc[2005, "price_estimated"] and not h.loc[2015, "price_estimated"]
    assert h["median_price_all"].between(100000, 600000).all()
    # crash then recovery
    assert h.loc[2013, "rppi_national"] < 0.7 * h.loc[2007, "rppi_national"]
    r = h.dropna(subset=["rent_dublin_monthly"])
    assert (r["rent_dublin_monthly"] > r["rent_other_counties_mean_monthly"]).all()
    assert r["rent_dublin_monthly"].between(800, 3000).all()


def test_affordability_ratios_sane_and_survey_marked():
    a = load("affordability").set_index("year")
    assert a["earnings_survey"].dropna().nunique() == 2
    assert a["house_price_to_avg_earnings"].dropna().between(3, 12).all()
    assert a["rent_dublin_pct_avg_gross_earnings"].dropna().between(15, 70).all()
    assert "house_price_to_median_equiv_income" not in a.columns  # mixes household price with per-adult-equivalent income
