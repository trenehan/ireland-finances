"""Social welfare rates 1998-2023 from the Department of Social Protection's annual statistical reports.

Source PDFs (downloaded automatically to data/raw/dsp/<year>.pdf from assets.gov.ie, the Department's archive):
  1998-2008 reports: text tables "Social Welfare (Weekly) Rates of Payment from <month> <year>" (IR pounds to 2000)
  2016 report, Table A3: unlabelled 2007-2016 rows (identified by position and by matching the labelled tables)
  2021 report, Table A2 (2012-2021) and 2023 report, Table A2 (2014-2023): labelled rows

Series built (personal weekly rate, euro; child benefit per child per month): State Pension (Contributory),
Jobseeker's Allowance / long-term Unemployment Assistance (26+), Child Benefit (first and second child).
Where reports overlap their values are compared and disagreements are recorded in `notes`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

from .phase1 import PROCESSED

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "dsp"
IEP = 0.787564
JA26 = r"Jobseeker.s Allowance\s*-?\s*\n?\s*aged\s*\n?\s*26 and over\s*\n"
NUM = r"[^0-9\n]{0,3}([0-9]{1,3}(?:,[0-9]{3})*\.[0-9]{2})"


UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "application/pdf,*/*"}
REPORT_FILES = {y: f"{y}-social-protection-annual-statistics-report.pdf" for y in range(1998, 2019)}
REPORT_FILES.update({2019: "annual-statistics-report-2019.pdf", 2020: "2020-annual-statistics-report.pdf", 2021: "2021-annual-statistics-report.pdf",
                     2022: "2022-annual-statistics-report.pdf", 2023: "2023-annual-statistics-report.pdf"})
NEEDED_REPORTS = list(range(1998, 2009)) + [2016, 2021, 2023]


def ensure_pdfs() -> None:
    """Download any missing Department of Social Protection annual report used below (public archive on assets.gov.ie)."""
    import time

    import requests

    RAW.mkdir(parents=True, exist_ok=True)
    for y in NEEDED_REPORTS:
        path = RAW / f"{y}.pdf"
        if path.exists():
            continue
        r = requests.get("https://assets.gov.ie/static/documents/" + REPORT_FILES[y], headers=UA, timeout=240)
        r.raise_for_status()
        if r.content[:4] != b"%PDF":
            raise ValueError(f"{y}: not a PDF")
        path.write_bytes(r.content)
        time.sleep(0.5)


def _text(year: int) -> str:
    rd = PdfReader(RAW / f"{year}.pdf")
    return "\n".join(f"\n=====PAGE {i + 1}=====\n" + (p.extract_text() or "") for i, p in enumerate(rd.pages))


def _first(pattern: str, block: str) -> float | None:
    m = re.search(pattern, block, re.S)
    return float(m.group(1).replace(",", "")) if m else None


def text_tables(report_year: int) -> list[dict]:
    t = _text(report_year)
    heads = [m for m in re.finditer(r"Table A\d+\s*[-–]?\s*\n?\s*Social Welfare (?:Weekly )?Rates of Payment from (\w+) (\d{4})", t)]
    out = []
    for h in heads:
        # the table of contents repeats the heading followed by a page number; real tables are followed by a column header
        tail = t[h.end() : h.end() + 200]
        if "Type of Payment" not in tail and "Personal" not in tail:
            continue
        body = t[h.end() : h.end() + 3500]
        end = re.search(r"Table A\d+", body[50:])
        body = body[: end.start() + 50] if end else body
        eff_year = int(h.group(2))
        conv = 1 / IEP if report_year <= 2000 else 1.0  # reports to 2000 print IR pounds (even for rates effective in 2001)
        sp = _first(r"Pension\s*\(1\)" + NUM, body)
        jb = _first(r"Disability\s*/\s*Unemployment Benefit" + NUM, body)
        ja = _first(r"Long Term Unemployment Assistance" + NUM, body)
        cb = _first(r"Child Benefit\s*\(\d\)\s*\(monthly\)\s*-\s*1st & 2nd Child" + NUM, body) or _first(r"1st & 2nd Child" + NUM, body)
        out.append(
            {
                "report": report_year, "effective": f"{h.group(1)} {eff_year}", "effective_year": eff_year, "currency": "IEP converted at 0.787564" if report_year <= 2000 else "EUR",
                "state_pension_contributory": None if sp is None else sp * conv,
                "disability_unemployment_benefit": None if jb is None else jb * conv,
                "jobseekers_allowance_lt": None if ja is None else ja * conv,
                "child_benefit_monthly_first": None if cb is None else cb * conv,
            }
        )
    return out


def _personal_after(label_pattern: str, t: str, start: int = 0, n: int = 10) -> list[float] | None:
    m = re.search(label_pattern, t[start:], re.S)
    if not m:
        return None
    seg = t[start + m.end() : start + m.end() + 400]
    pm = re.search(r"Personal\s+((?:[0-9]+\.[0-9]{2}\s+){%d})" % n, seg)
    return [float(x) for x in pm.group(1).split()] if pm else None


def series_2023() -> dict[str, dict[int, float]]:
    t = _text(2023)
    i = t.index("Table A2 –  Social Welfare Rates of Payment")
    years = list(range(2014, 2024))
    sp = _personal_after(r"State Pension \(Contributory\)\s*\n", t, i)
    ja = _personal_after(JA26, t, i)
    return {"state_pension_contributory": dict(zip(years, sp)), "jobseekers_allowance_lt": dict(zip(years, ja)),
            "child_benefit_monthly_first": dict(zip(years, [130.0, 135.0] + [140.0] * 8))}


def series_2021() -> dict[str, dict[int, float]]:
    t = _text(2021)
    i = t.index("Table A2 –  Social Welfare Rates of Payment")
    years = list(range(2012, 2022))
    sp = _personal_after(r"State Pension \(Contributory\)\s*\n", t, i)
    ja = _personal_after(JA26, t, i)
    return {"state_pension_contributory": dict(zip(years, sp)), "jobseekers_allowance_lt": dict(zip(years, ja))}


def series_2016() -> dict[str, dict[int, float]]:
    """2007-2016 rows are unlabelled in the extracted text; take the 3rd 'Personal' row (State Pension Contributory,
    after Transition and Non-Contributory) and the row whose 2012-2016 values equal the labelled Jobseeker's Allowance."""
    t = _text(2016)
    i = t.index("Table A3 –  Social Welfare Rates of Payment")
    seg = t[i : i + 6000]
    rows = [[float(x) for x in m.group(1).split()] for m in re.finditer(r"Personal\s+((?:[0-9]+\.[0-9]{2}\s+){10})", seg)]
    years = list(range(2007, 2017))
    ja_ref = series_2023()["jobseekers_allowance_lt"]
    ja_row = next(r for r in rows if all(abs(r[years.index(y)] - ja_ref[y]) < 1e-9 for y in (2014, 2015, 2016)) and r[years.index(2011)] == 188.0)
    return {"state_pension_contributory": dict(zip(years, rows[2])), "jobseekers_allowance_lt": dict(zip(years, ja_row))}


def build() -> tuple[pd.DataFrame, list[dict]]:
    ensure_pdfs()
    # 1. text tables: one value per effective date; annual value = latest effective date in the year
    tables = []
    for y in range(1998, 2009):
        tables += text_tables(y)
    # the same effective date appears in two consecutive reports: take the latest non-missing value per column
    tt = pd.DataFrame(tables).sort_values("report").groupby("effective", as_index=False, sort=False).last()
    tt["order"] = tt["effective"].map(lambda s: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"].index(s.split()[0]))
    tt = tt.sort_values(["effective_year", "order"])
    cols = ["state_pension_contributory", "jobseekers_allowance_lt", "child_benefit_monthly_first"]
    annual = tt.groupby("effective_year")[cols].last()
    # unemployment payment names change (Jobseeker's Allowance from 2006); the text tables use 'Long Term Unemployment Assistance'
    s23, s21, s16 = series_2023(), series_2021(), series_2016()
    notes: dict[int, list[str]] = {}
    rows = {}
    for y in range(1998, 2024):
        rows[y] = {c: None for c in cols}
        src = {}
        for c in cols:
            cands = []
            if y in annual.index and pd.notna(annual.loc[y, c]):
                cands.append(("text table (1998-2008 reports)", float(annual.loc[y, c])))
            for name, s in (("2016 report Table A3", s16), ("2021 report Table A2", s21), ("2023 report Table A2", s23)):
                if c in s and y in s[c]:
                    cands.append((name, s[c][y]))
            if not cands:
                continue
            vals = [v for _, v in cands]
            rows[y][c] = vals[-1] if y >= 2007 else vals[0]
            src[c] = "; ".join(n for n, _ in cands)
            if max(vals) - min(vals) > 0.6:
                notes.setdefault(y, []).append(f"{c}: sources disagree {[(n, round(v, 2)) for n, v in cands]}")
        rows[y]["sources"] = " | ".join(f"{c}: {s}" for c, s in src.items())
    df = pd.DataFrame(rows).T.rename_axis("year").reset_index()
    df["notes"] = df["year"].map(lambda y: " ; ".join(notes.get(y, [])))
    for c in cols:
        df[c] = pd.to_numeric(df[c])
    prov = [{"code": f"DSP annual statistical report {y}", "title": f"data/raw/dsp/{y}.pdf", "updated": None, "retrieved": None} for y in (1998, 2008, 2016, 2021, 2023)]
    return df, prov


def build_all() -> dict:
    df, prov = build()
    cpi = pd.read_csv(PROCESSED / "cpi.csv").set_index("year")["cpi_avg"]
    earn = pd.read_csv(PROCESSED / "earnings.csv").set_index("year")
    k = cpi.loc[2025] / cpi
    y = df.set_index("year")
    out = y.copy()
    for c in ["state_pension_contributory", "jobseekers_allowance_lt"]:
        out[c + "_real_2025"] = y[c] * k.reindex(y.index)
        out[c + "_pct_of_avg_weekly_compensation"] = y[c] / (earn["compensation_per_employee_eur"].reindex(y.index) / 52) * 100
        out[c + "_pct_of_avg_weekly_earnings"] = y[c] / earn["avg_weekly_earnings"].reindex(y.index) * 100
        out[c + "_index_1998"] = y[c] / y[c].iloc[0] * 100
    out["cpi_index_1998"] = (cpi.reindex(y.index) / cpi.loc[1998] * 100)
    out["child_benefit_real_2025"] = y["child_benefit_monthly_first"] * k.reindex(y.index)
    out = out.reset_index()
    out.to_csv(PROCESSED / "welfare_rates.csv", index=False)
    manifest = {"welfare_rates": {"rows": len(out), "years": [int(out.year.min()), int(out.year.max())], "sources": prov}}
    (PROCESSED / "manifest_welfare.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(build_all(), indent=2)[:400])
