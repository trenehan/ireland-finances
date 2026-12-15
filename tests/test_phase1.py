"""Validation checks on the processed Phase 1 datasets (run after `python -m irefin.phase1`)."""
from pathlib import Path

import pandas as pd
import pytest

P = Path(__file__).resolve().parents[1] / "data" / "processed"


def load(name):
    return pd.read_csv(P / f"{name}.csv")


def test_national_accounts_complete_and_consistent():
    df = load("national_accounts")
    assert list(df["year"]) == list(range(1995, 2026))
    assert df[["gdp", "gni", "gni_star", "gnp"]].notna().all().all()
    # Modified GNI* strips out multinational distortions, so it should never exceed GDP
    assert (df["gni_star"] <= df["gdp"]).all()
    # The gap should be small in 1995 and large recently (known structural feature)
    assert df.loc[df.year == 1995, "gdp_to_gni_star"].iloc[0] < 1.2
    assert df.loc[df.year == 2025, "gdp_to_gni_star"].iloc[0] > 1.5


def test_population_plausible():
    df = load("population_migration")
    assert df["year"].min() == 1995
    assert df["population_thousands"].between(3500, 6000).all()
    # net = immigrants - emigrants (rounding tolerance)
    d = (df["immigrants_thousands"] - df["emigrants_thousands"] - df["net_migration_thousands"]).abs()
    assert (d.dropna() < 0.25).all()


def test_cpi_monotonic_level_and_complete_years():
    df = load("cpi")
    assert list(df["year"]) == list(range(1995, 2026))
    infl = df.set_index("year")["inflation_pct"]
    assert infl.dropna().between(-5, 10).all()
    # Known history: price falls in 2009-2010 (crash), spike in 2022 (energy shock)
    assert infl[2009] < 0
    assert infl[2022] > 5


def test_earnings_break_is_marked_and_values_plausible():
    df = load("earnings")
    assert set(df["survey"].dropna()) == {"QIMA1 (10+ persons, to 2006)", "EHA05 (EHECS, 2008+)"}
    assert 2007 not in set(df.dropna(subset=["survey"])["year"])  # documented gap
    assert df["avg_weekly_earnings"].dropna().between(300, 1200).all()
    c = df["compensation_per_employee_eur"].dropna()
    assert c.between(15000, 100000).all()
