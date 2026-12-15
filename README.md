# Ireland-Finances

Data-driven analysis of Irish public finances and household living standards since 1995. See [PLAN.md](PLAN.md).

## Run

```bash
pip install -r requirements.txt
set PYTHONPATH=src   # PowerShell: $env:PYTHONPATH="src"
python -m irefin.phase1      # fetch from CSO (cached in data/raw) and build data/processed/*.csv
python -m irefin.phase2      # government accounts, tax mix, COFOG, debt (needs phase 1 output)
python -m irefin.phase3      # living costs, median income, housing, affordability (needs phases 1-2)
python -m irefin.phase4      # poverty, inequality, tax concentration, factor shares, wealth (needs phases 1-3)
python -m irefin.phase5      # population/capacity, spending vs outcomes (needs phases 1-4)
python -m irefin.phase6      # tax journey and allocation from data/rules/tax_rules.csv (needs phases 1-5)
python -m irefin.calc 100000 2025   # one-off tax calculation for a single PAYE employee
python -m irefin.gaps        # long-run house prices, mortgage rates, waiting lists, Eurostat net earnings cross-check (downloads NTPF/housing CSVs to data/raw)
python -m irefin.welfare     # welfare rates 1998-2023 (downloads the DSP annual reports from assets.gov.ie if missing)
python -m irefin.peers       # Eurostat peer comparison
python -m irefin.scorecard   # hypothesis scorecard (criteria fixed in the code)
python -m irefin.report      # writes docs/index.html (open it in a browser)
python -m irefin.tool        # writes docs/tool.html + engine.js: personal pay-and-tax tool (static; open via a local server, e.g. python -m http.server --directory docs)
python -m pytest -q
```

- `data/raw/cso/`: raw JSON-stat responses with retrieval timestamps (pass `refresh=True` to `cso.load` to re-download)
- `data/processed/`: tidy CSVs and `manifest.json` (source table codes, CSO last-updated, retrieval time)

## Live site

The report and the personal tool are served from `docs/` with GitHub Pages: https://trenehan.github.io/ireland-finances/ (report) and https://trenehan.github.io/ireland-finances/tool.html (tool). Rebuild the pages with `python -m irefin.report` and `python -m irefin.tool`, run the tests, then commit and push; Pages republishes from the `main` branch.

## Sources and reuse

Data comes from the CSO (PxStat, CC BY 4.0), Eurostat, the Revenue Commissioners (statistical reports), the Department of Finance, the Department of Social Protection (annual statistical reports), the Department of Housing, the National Treatment Purchase Fund and the Central Bank of Ireland. Each dataset stays subject to its publisher's terms; source tables, update dates and retrieval times are recorded in `data/processed/manifest*.json`. The raw downloads in `data/raw/` are not committed (about 200 MB); the pipeline modules download them again. The exception is the Revenue statistical reports (1996 to 2011): the income tax tables in them were transcribed into `data/rules/tax_rules.csv` by hand, with the report URLs cited on each row (`https://www.revenue.ie/en/corporate/documents/statistics/archive/statistical-report-YYYY.pdf`). Hand-curated tax rules are in `data/rules/` with a source and confidence for every row. This is analysis for information, not tax, legal or financial advice. Code is under the MIT licence (`LICENSE`); the written analysis, compiled tax rules and derived tables are under CC BY 4.0 (`LICENSE-ANALYSIS.md`), which does not change the terms of the underlying source data.
