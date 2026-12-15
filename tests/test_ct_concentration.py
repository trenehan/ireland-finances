"""The curated corporation tax concentration tables (Revenue 'Corporation Tax payments and returns' reports)."""
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def ct():
    return pd.read_csv(ROOT / "data" / "curated" / "corporation_tax_concentration.csv").set_index("year")


def test_every_row_has_a_source_and_basis(ct):
    assert list(ct.index) == list(range(2009, 2026))
    assert ct["source"].str.startswith("https://www.revenue.ie/en/corporate/documents/research/ct-analysis-").all()
    assert ct["table_note"].str.len().gt(5).all()
    assert (ct.loc[2024:2025, "basis"] == "net CT receipts excluding CJEU one-off").all()


def test_reported_share_matches_amount_over_total_where_both_exist(ct):
    d = ct.dropna(subset=["net_ct_total_eur_m"])
    implied = d["top10_companies_eur_m"] / d["net_ct_total_eur_m"] * 100
    assert ((implied - d["top10_share_reported_pct"]).abs() < 1.0).all(), (implied - d["top10_share_reported_pct"])


def test_tiers_are_nested_and_ownership_adds_up(ct):
    d = ct.dropna(subset=["top100_companies_eur_m"])
    assert (d["top100_companies_eur_m"] > d["top10_companies_eur_m"]).all()
    assert (d["top100_companies_eur_m"] < d["net_ct_total_eur_m"]).all()
    assert (d["top10_groups_eur_m"] >= d["top10_companies_eur_m"]).all()  # groups combine affiliates
    o = ct.dropna(subset=["foreign_owned_mnc_eur_m"])
    s = o["foreign_owned_mnc_eur_m"] + o["irish_owned_mnc_eur_m"] + o["non_mnc_domestic_eur_m"]
    assert ((s - o["net_ct_total_eur_m"]).abs() <= 10).all(), (s - o["net_ct_total_eur_m"])


def test_known_published_statements(ct):
    # Statements printed in the reports' summaries
    assert ct.loc[2022, "top10_share_reported_pct"] == 57 and ct.loc[2023, "top10_share_reported_pct"] == 52  # 2024 report: "52 per cent ... decrease from 57"
    assert ct.loc[2024, "top10_share_reported_pct"] == 57 and ct.loc[2025, "top10_share_reported_pct"] == 56  # 2026 report
    assert ct.loc[2025, "net_ct_total_eur_m"] == 32942 and ct.loc[2024, "net_ct_total_eur_m"] == 28115
    assert round(ct.loc[2025, "foreign_owned_mnc_eur_m"] / ct.loc[2025, "net_ct_total_eur_m"] * 100) == 87
    assert round(ct.loc[2024, "foreign_owned_mnc_eur_m"] / ct.loc[2024, "net_ct_total_eur_m"] * 100) == 88


def test_cohort_table_overlaps_the_main_series(ct):
    c = pd.read_csv(ROOT / "data" / "curated" / "corporation_tax_top10_cohorts.csv").set_index("year")
    assert c.loc[2025, "top10_of_2025_paid_eur_m"] == ct.loc[2025, "top10_companies_eur_m"]  # same cell, two tables
    assert c.loc[2021, "top10_of_2021_paid_eur_m"] == ct.loc[2021, "top10_companies_eur_m"]
    assert c.loc[2021, "top10_of_2025_paid_eur_m"] < c.loc[2025, "top10_of_2025_paid_eur_m"] / 2  # the group's tax roughly tripled


def test_report_shows_the_charts_and_names_no_company_as_a_payer_from_revenue_data():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert 'id="c_ct10"' in html and 'id="c_ctt"' in html and 'id="c_cto"' in html
    assert "cannot be named from official data" in html
