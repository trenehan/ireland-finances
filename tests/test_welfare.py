"""Tests for the welfare-rate series built from the Department of Social Protection reports."""
from pathlib import Path

import pandas as pd
import pytest

P = Path(__file__).resolve().parents[1] / "data" / "processed"


@pytest.fixture(scope="module")
def w():
    return pd.read_csv(P / "welfare_rates.csv").set_index("year")


def test_coverage_and_known_gaps(w):
    assert list(w.index) == list(range(1998, 2024))
    assert w["state_pension_contributory"].notna().all() and w["jobseekers_allowance_lt"].notna().all()
    assert w["child_benefit_monthly_first"].isna().sum() == 6 and w["child_benefit_monthly_first"].loc[2008:2013].isna().all()  # documented gap


def test_values_match_the_printed_tables(w):
    # Table A16 (June 1998): State Pension (Contributory) personal IEP83.00, Unemployment Assistance IEP70.50
    assert w.loc[1998, "state_pension_contributory"] == pytest.approx(83.00 / 0.787564, abs=0.01)
    assert w.loc[1998, "jobseekers_allowance_lt"] == pytest.approx(70.50 / 0.787564, abs=0.01)
    # Table A17 (April 2001, euro) and A17 (January 2005); 2023 report Table A2
    assert w.loc[2001, "state_pension_contributory"] == 134.59 and w.loc[2001, "jobseekers_allowance_lt"] == 108.56
    assert w.loc[2005, "state_pension_contributory"] == 179.30 and w.loc[2005, "jobseekers_allowance_lt"] == 148.80
    assert w.loc[2023, "state_pension_contributory"] == 265.30 and w.loc[2023, "jobseekers_allowance_lt"] == 220.00


def test_currency_changeover_is_continuous(w):
    # IEP106.00 (2000 report, June 2001 rate) and EUR134.59 (2001 report, April 2001) are the same rate: no jump from unit mix-ups
    assert w["state_pension_contributory"].pct_change().dropna().between(-0.01, 0.15).all()


def test_overlapping_sources_agree(w):
    assert w["notes"].isna().all(), w["notes"].dropna().to_dict()  # 2016, 2021 and 2023 reports agree where they overlap


def test_derived_columns(w):
    cpi = pd.read_csv(P / "cpi.csv").set_index("year")["cpi_avg"]
    assert w.loc[1998, "state_pension_contributory_index_1998"] == pytest.approx(100.0)
    for y in (1998, 2010, 2023):
        expected = w.loc[y, "state_pension_contributory"] * cpi.loc[2025] / cpi.loc[y]
        assert w.loc[y, "state_pension_contributory_real_2025"] == pytest.approx(expected)
    assert w["jobseekers_allowance_lt_pct_of_avg_weekly_compensation"].dropna().between(10, 30).all()
