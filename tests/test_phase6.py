"""Tests for the tax engine and phase 6 outputs.

Independent checks use figures printed in Department of Finance documents (not the rules table):
- TSG 12/06 Table 5: entry point to income tax for a single person 2002 EUR10,900, 2005 EUR14,250, 2008 EUR18,300
- Review of the Personal Tax System (2023) Table 8: entry point 2010 EUR18,300 and 2023 EUR17,750
- Same Review: top marginal rate for PAYE = 40% + 8% USC + 4% PRSI (the 55% quoted includes a 3% non-PAYE surcharge)
"""
from pathlib import Path

import pandas as pd
import pytest

from irefin import taxengine as te

P = Path(__file__).resolve().parents[1] / "data" / "processed"


@pytest.fixture(scope="module")
def rules():
    return te.load_rules()


@pytest.mark.parametrize("year,expected", [(2002, 10900), (2005, 14250), (2008, 18300), (2010, 18300), (2023, 17750)])
def test_entry_point_matches_dept_of_finance(rules, year, expected):
    assert te.entry_point(year, rules) == pytest.approx(expected, abs=1)
    # and the engine actually charges nothing at that income and something just above
    assert te.income_tax(expected, rules.loc[year]) == pytest.approx(0, abs=0.5)
    assert te.income_tax(expected + 1000, rules.loc[year]) > 100


def test_2026_hand_calculation_for_100k(rules):
    t = te.compute(100_000, 2026, rules)
    assert t.income_tax == pytest.approx(0.2 * 44_000 + 0.4 * 56_000 - 4_000)  # 27,200
    usc = 12012 * 0.005 + (28700 - 12012) * 0.02 + (70044 - 28700) * 0.03 + (100000 - 70044) * 0.08
    assert t.usc == pytest.approx(usc)
    assert t.prsi == pytest.approx(100_000 * (0.75 * 4.2 + 0.25 * 4.35) / 100)
    assert t.net == pytest.approx(100_000 - 27_200 - usc - t.prsi)


def test_top_marginal_rate_for_paye_2023(rules):
    a, b = te.compute(200_000, 2023, rules), te.compute(201_000, 2023, rules)
    marginal = (b.total_direct - a.total_direct) / 1000
    assert marginal == pytest.approx(0.40 + 0.08 + 0.04, abs=1e-9)


def test_usc_exemption_threshold(rules):
    r = rules.loc[2023]
    assert te.usc(13_000, r) == 0.0
    assert te.usc(13_001, r) > 60


def test_income_tax_monotonic_and_never_negative(rules):
    for y in rules.index:
        vals = [te.income_tax(g, rules.loc[y]) for g in range(0, 300_000, 5_000)]
        assert min(vals) >= 0 and vals == sorted(vals)


def test_rules_table_integrity(rules):
    assert {"complete", "partial", "income_tax_only"} >= set(rules["coverage"])
    assert rules["sources"].notna().all() and rules["confidence"].isin(["high", "medium"]).all()
    assert rules[["std_rate", "higher_rate", "band_single"]].notna().all().all()
    assert rules.loc[rules["income_tax_basis"] == "credits", "credit_total_single_employee"].notna().all()
    assert rules.loc[rules["income_tax_basis"] == "allowances", "allowance_total_single_employee"].notna().all()
    comp = rules[rules["coverage"] == "complete"]
    assert list(comp.index) == list(range(2001, 2028))
    modern = comp.loc[2011:]
    assert modern[["usc_exempt", "usc_l1", "usc_r1", "usc_l2", "usc_r2", "usc_l3", "usc_r3", "usc_r4", "prsi_rate_employee"]].notna().all().all()
    # 2001-2010: health levy, income levy and PRSI live in the derived levies table
    lev = te.load_levies()
    assert set(lev["year"]) == set(range(2001, 2011))
    assert abs(lev.groupby("year")["weight"].sum() - 1).max() < 1e-9
    assert (lev["confidence"] == "medium").all() and lev["source"].str.contains("Eurostat").all()
    assert set(rules.loc[1995:1998, "income_tax_basis"]) == {"allowances"} and set(rules.loc[1999:, "income_tax_basis"]) == {"credits"}
    # every medium-confidence row must say why
    assert (rules.loc[rules["confidence"] == "medium", "notes"].fillna("").str.len() > 20).all()


def test_incomplete_years_never_report_a_net_pay():
    j = pd.read_csv(P / "tax_journey.csv")
    inc = j[j["coverage"] != "complete"]
    assert len(inc) > 0
    assert inc["net_pay"].isna().all() and inc["usc"].isna().all() and inc["prsi"].isna().all()
    assert inc["net_pay_if_income_tax_only"].notna().all()


def test_journey_adds_up_and_is_real_for_the_100k_case():
    j = pd.read_csv(P / "tax_journey.csv")
    c = j[(j["coverage"] == "complete") & (j["scenario"] == "real_100000")].set_index("year")
    assert list(c.index) == list(range(2001, 2026))
    assert ((c["gross_nominal"] - c["total_direct_tax"] - c["net_pay"]).abs() < 0.05).all()
    assert c.loc[2025, "gross_nominal"] == pytest.approx(100_000)
    assert c.loc[2025, "net_pay_2025_prices"] == pytest.approx(c.loc[2025, "net_pay"])
    assert (c["total_tax_pct_gross"] > c["direct_tax_pct_gross"]).all()


def test_allocation_sums_to_estimated_tax():
    j = pd.read_csv(P / "tax_journey.csv")
    a = pd.read_csv(P / "tax_allocation.csv")
    tot = a.groupby(["year", "scenario"])["euro"].sum()
    ref = j.dropna(subset=["total_tax_estimate"]).set_index(["year", "scenario"])["total_tax_estimate"].reindex(tot.index)
    assert ((tot - ref).abs() < 0.01).all()
    assert a.groupby(["year", "scenario"])["share_of_spending_pct"].sum().sub(100).abs().max() < 1e-6
    assert set(a["function"]) >= {"Health", "Education", "Social protection"}


IEP = 0.787564  # IR pounds per euro (fixed conversion rate)


def _iep_tax(gross_iep: float, year: int, rules) -> float:
    """Engine income tax for a single employee, in and out of IR pounds, for pre-2002 years."""
    return te.income_tax(gross_iep / IEP, rules.loc[year]) * IEP


def test_revenue_specimen_incomes_1997_98(rules):
    # Revenue Statistical Report 1997, Table IT5: tax on specimen incomes, single person, tax year 1997-98 (IR pounds)
    # (the EUR4,000 row is nil because of the exempt-income limit, which is not modelled, so it is not tested)
    for income, tax in [(5_000, 338), (8_000, 1_118), (10_000, 1_638), (15_000, 3_246), (20_000, 5_646), (50_000, 20_046), (75_000, 32_046)]:
        assert _iep_tax(income, 1997, rules) == pytest.approx(tax, abs=1), income


def test_revenue_specimen_incomes_1998_99(rules):
    # Revenue Statistical Report 1998, Table IT5, tax year 1998-99
    for income, tax in [(5_000, 252), (10_000, 1_452), (15_000, 2_883), (20_000, 5_183)]:
        assert _iep_tax(income, 1998, rules) == pytest.approx(tax, abs=1), income


def test_revenue_specimen_incomes_1999_2000(rules):
    # Revenue Statistical Report 1999, Table IT5, tax year 1999-2000 (allowances now standard-rated credits)
    for income, tax in [(5_000, 0), (10_000, 1_152), (20_000, 4_872), (50_000, 18_672), (100_000, 41_672)]:
        assert _iep_tax(income, 1999, rules) == pytest.approx(tax, abs=1), income


def test_2001_2010_levies_include_the_2009_two_regime_year():
    lev = te.load_levies()
    r = te.compute(60_000, 2009, te.load_rules(), lev)
    a, b = lev[(lev.year == 2009) & (lev.regime == "Jan-Apr")].iloc[0], lev[(lev.year == 2009) & (lev.regime == "May-Dec")].iloc[0]
    expected = (4 / 12) * (0.02 * 60_000 + 0.01 * 60_000) + (8 / 12) * (0.04 * 60_000 + 0.02 * 60_000)
    assert r.levies == pytest.approx(expected)
    assert (a["weight"], b["weight"]) == (pytest.approx(4 / 12), pytest.approx(8 / 12))
