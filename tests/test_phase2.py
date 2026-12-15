"""Validation checks on the processed Phase 2 datasets (run after `python -m irefin.phase2`)."""
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parents[1] / "data" / "processed"


def load(name):
    return pd.read_csv(P / f"{name}.csv")


def test_accounts_balance_identity():
    a = load("gov_accounts")
    assert list(a["year"]) == list(range(1995, 2026))
    diff = (a["revenue_total"] - a["expenditure_total"] - a["balance"]).abs()
    assert (diff < 5).all(), a.loc[diff >= 5, ["year"]].assign(diff=diff)


def test_tax_components_add_up():
    t = load("tax_composition")
    parts = t["indirect_taxes_d2"] + t["direct_taxes_d5"] + t["capital_taxes"]
    assert ((parts - t["taxes_total"]).abs() < 5).all()
    # corporation tax is part of direct taxes, and income tax likewise
    assert (t["corporation_tax"] + t["income_tax"] <= t["direct_taxes_d5"] + 1).all()


def test_cofog_functions_sum_to_total():
    c = load("cofog")
    tot = c[c.code == "TOTAL"].set_index("year")["eur_m"].dropna()
    l1 = c[c.level == 1].groupby("year")["eur_m"].sum().reindex(tot.index)
    assert ((l1 - tot).abs() / tot < 0.001).all()


def test_cofog_matches_cso_total_expenditure():
    # Two independent sources (Eurostat COFOG vs CSO ESA2010 accounts) should agree closely
    c = load("cofog")
    tot = c[c.code == "TOTAL"].set_index("year")["eur_m"].dropna()
    a = load("gov_accounts").set_index("year")["expenditure_total"].reindex(tot.index)
    rel = ((tot - a).abs() / a)
    # Close agreement from 1998 onwards
    assert (rel[rel.index >= 1998] < 0.005).all(), rel[(rel.index >= 1998) & (rel >= 0.005)]
    # KNOWN DISCREPANCY 1995-1997 (up to ~5%): Eurostat's pre-1999 figures look like an older
    # backcast not fully revised to ESA2010. Documented in PLAN.md; both sources are kept.
    assert (rel[rel.index < 1998] < 0.06).all()


def test_debt_matches_cso_after_2000():
    s = load("gov_summary").set_index("year")
    cso_debt = cso_gross_debt()
    rel = ((s["gross_debt"] - cso_debt).abs() / cso_debt).dropna()
    assert (rel < 0.01).all(), rel[rel >= 0.01]


def cso_gross_debt():
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from irefin import cso

    d = cso.load("GFA13")
    d = d[d["Item"].str.contains("GGDebt")]
    return d.assign(year=d["Year"].astype(int)).set_index("year")["value"]


def test_summary_real_and_ratios_sane():
    s = load("gov_summary").set_index("year")
    assert abs(s.loc[2025, "deflator_to_2025"] - 1) < 1e-9
    assert s["revenue_total_pct_gdp"].between(15, 50).all()
    assert s["expenditure_total_real_per_head"].between(5000, 40000).all()
    # known history: bank-rescue spike (2010) and low interest burden since 2020
    assert s.loc[2010, "balance_pct_gdp"] < -20
    assert s.loc[2024, "interest_pct_revenue"] < 5
