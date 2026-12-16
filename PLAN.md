# Ireland-Finances: Project Plan

## Central question
Ireland looks rich on paper, yet poverty and cost-of-living stress seem widespread, and it feels worse than in 1995 when the country was far poorer. **Why?** Answer it from data (1995 to present), not from assumptions.

## Principles
1. No conclusion is written before the data. Each hypothesis ends supported, refuted or inconclusive, reported equally.
2. Distribution first, averages second: every mean is shown beside the median and by decile.
3. Track cohorts (median earner, bottom 20%, top 10%, renter, owner, family with children) against their own real cost of living.
4. Test composition effects explicitly (e.g. more high earners lifting the mean while the typical person stalls).
5. Every number is traceable: source series, version, retrieval date. Hand-curated data is flagged and double-sourced.
6. Show uncertainty and mark series breaks (e.g. ECHP to EU-SILC around 2003).
7. Separate "what the data shows" from "possible explanations". Correlation stays correlation.

## Hypotheses to test (no presumed winner)
| # | Explanation | Evidence |
|---|---|---|
| 1 | Wealth is partly an illusion (multinational distortion of GDP) | GDP vs GNI* vs household disposable income vs median income per head |
| 2 | Wealth is real but concentrated | Income/wealth by decile, profit vs wage share, corporation tax concentration |
| 3 | Housing absorbs the gains | Housing cost share of income, price-to-income, income after housing costs |
| 4 | Cost of living outran wages in specific areas | CPI sub-indices (rent, energy, childcare, health, insurance, transport) vs wages |
| 5 | Government income is high but not reaching people | Tax vs spending by function, per head, real terms; interest, pay, pensions vs services; outputs |
| 6 | Population growth outpaced capacity | Population, net migration vs housing completions, beds, school places, infrastructure per head |
| 7 | Reliance on windfall corporation tax | CT share of revenue; budget without it |
| 8 | Poverty measurement effects | Consistent poverty, deprivation, at-risk-of-poverty; behaviour of relative measures |

## Core views
1. The money flow: where income comes from and goes, 1995+, real and per head.
2. Rich on paper, poor in the pocket.
3. 1995 vs now for typical households (includes the EUR100k earner tax journey as one case).
4. Hypothesis scorecard.

Standing analysis: "Is the typical person better or worse off than in 1995?" Real median and decile disposable income by household type, minus real essentials, with a decomposition of the change in the average into distribution shifts vs within-group shifts.

## Data sources
| Area | Source |
|---|---|
| Prices, wages, population, migration, housing | CSO PxStat (CPI, EHECS, PEA, RPPI), JSON-stat API |
| Govt spending by function | Eurostat COFOG, expenditure.gov.ie |
| Tax revenue | Revenue statistics, Dept of Finance |
| Tax rules by year | Revenue statistical reports (1996-2011), Dept of Finance and IZA tables, Chartered Accountants Ireland and Revenue pages (2008+); Eurostat net earnings for 2001-2010 levies and PRSI (manual, versioned table with sources) |
| Rents and house prices | RTB Rent Index (2008+), CSO RPPI and average prices, Dept of Housing |
| Household spending | CSO Household Budget Survey |
| Poverty and inequality | CSO SILC, Eurostat (ECHP 1995-2001, EU-SILC 2003+) |
| Energy | SEAI, CRU |
| International | Eurostat, OECD Taxing Wages |
| Migration and asylum | CSO, Dept of Justice / IPAS spend lines |
| Fiscal context | Fiscal Council, Central Bank, NTMA |
| Welfare and health access | Dept of Social Protection annual reports (rates 1998-2023), NTPF waiting lists |

## Architecture
fetch scripts (Python) -> raw/ -> clean + transform -> DuckDB/Parquet -> static JSON -> static web app (charts + calculator).
Tests: tax engine unit tests, data validation (totals reconcile, no gaps).

## Build phases
1. Foundation: repo, pipeline skeleton, CSO fetcher; GDP, GNI*, population, CPI, earnings from 1995.
2. Government accounts: revenue and spending by type/function, real and per head.
3. Household reality: disposable income, housing costs, cost-of-living sub-indices. **Includes time-to-afford metrics** (see Priority additions).
4. Distribution and poverty. **Includes age cohorts and wealth / profit-vs-wage share.**
5. Population and capacity. **Includes spending vs outcomes.**
6. Tax-journey tool (EUR100k adjustable).
7. Scorecard and narrative, **peer-country comparison**, methodology page.

## Priority additions (agreed)
1. **Time-to-afford metrics (Phase 3).** Express costs as hours of median pay rather than euro: a month's rent, a week's groceries, a year of childcare, a deposit. Cancels out inflation and compares 1995 with today directly. Includes years to save a deposit for a median earner and for a couple, and how long when also paying rent.
2. **Age cohorts (Phase 4).** Compare a 30-year-old in 1995, 2005, 2015 and 2025, since a national average can hide younger people doing much worse than older ones. Include tenure split (owner outright, owner with mortgage, private renter, social tenant).
3. **Spending vs outcomes (Phase 5).** Pair each spending line with a result: health spend with waiting lists and life expectancy, housing spend with homes delivered, education spend with attainment. Tests whether more money is buying more.
4. **Wealth and profit-vs-wage share (Phase 4).** Net worth by age and tenure (CSO / ECB household finance survey), and the share of output going to labour vs capital over time. Top-income evidence from Revenue income-band data.
5. **Peer-country comparison (Phase 7).** Denmark, Netherlands, Finland, Austria, UK on tax take, spending, poverty after transfers and housing costs, using purchasing-power-adjusted figures. Also: which countries today are at Ireland's 1995 income level.

## Status (December 2026)

**Live:** report https://trenehan.github.io/ireland-finances/ and personal tool https://trenehan.github.io/ireland-finances/tool.html (served from `docs/`; repo github.com/trenehan/ireland-finances). 71 tests pass.

| Layer | State | Entry point |
|---|---|---|
| Economy, population, CPI, earnings, 1995+ | Done | `irefin.phase1` |
| Government accounts, tax mix, COFOG, debt | Done | `irefin.phase2` |
| Household reality: CPI detail, median income, housing, affordability | Done (pre-2005 prices estimated) | `irefin.phase3`, `irefin.gaps` |
| Poverty, inequality, tax concentration, wage/profit shares, wealth | Done except age x tenure cohorts | `irefin.phase4` |
| Capacity and spending vs outcomes, waiting lists | Done (completions before 2012 are a proxy) | `irefin.phase5`, `irefin.gaps` |
| Tax rules 1995-2027, PAYE engine, tax journey | Income tax 1995-2027 from official tables; net pay complete 2001+ | `irefin.phase6`, `irefin.taxengine`, `irefin.calc` |
| Welfare rates 1998-2023 | Done (State Pension, Jobseeker's Allowance; Child Benefit partly) | `irefin.welfare` |
| Peer comparison, hypothesis scorecard, report | Done | `irefin.peers`, `irefin.scorecard`, `irefin.report` |
| Personal pay-and-tax tool | Done (single PAYE employee) | `irefin.tool` |
| Corporation tax concentration (top 10 / top 100 payers, ownership) | Done, 2009-2025, hand-compiled from Revenue reports | `data/curated/`, shown in the report |

**Still open** (details in the caveat sections below and in the Todo sections at the end):
- Tax: PRSI and levy rules for 1995-2000; couples, children and self-employment; the 2024-2025 PRSI rate and renters' tax credit differences; confirm the derived 2001-2010 levies against a rules document.
- Data: age x tenure cohorts (microdata); income after housing costs before 2005; rents before 2008; wealth before 2018; completions before 2012; welfare rates 1995-1997 and 2024-2026 and other payments; hours-of-work and deposit-saving metrics; childcare and grocery costs; staffing and teacher numbers.
- Product: fuller narrative text, treemap with drill-down, public/key-worker pay, governments and policy record (see the Todo sections).

The caveat sections are written phase by phase. Where a later pass superseded an earlier one (for example pre-2005 house prices, Eurostat poverty back to 1995, waiting lists), the earlier text is marked "superseded".

### Known data gaps (found in Phase 1)
- CSO earnings: the old survey (QIMA1, 1996-2006, firms with 10+ staff) and the new EHECS (EHA05, 2008+) are different surveys. Levels are not comparable across the break and 2007 is unpublished. Compensation per employee (national accounts, 1998+) is the consistent long-run alternative.
- CSO functional government spending (GFA04) starts in 2000; Eurostat COFOG (80 function codes) covers 1995+ and is used for the functional split.
- Eurostat total expenditure and CSO total expenditure differ by up to ~5% in 1995-1997 (agree within 0.5% from 1998). Both are official; Eurostat's early years look like an older backcast. Treat 1995-1997 functional shares as approximate.
- Tax composition (income tax, VAT, corporation tax) from CSO starts in 2000; 1995-1999 would need Revenue/Dept of Finance data.
- 2025 values are preliminary/forecast in places (Eurostat has no 2025 COFOG yet; CSO 2025 totals may be revised).
- 2009-2010 expenditure includes one-off bank-rescue capital transfers (2010 deficit about 32% of GDP). Compare "underlying" spending by excluding exp_capital_transfers.

### Known data gaps and caveats (found in Phase 3)
- No consistent CSO median-income series before 2005 (SILC starts 2004/05; the earlier ECHP survey is not on PxStat). SUPERSEDED for the national picture: Eurostat's EU-SILC/ECHP tables give median income and poverty from 1995 (see Phase 4). Median equivalised income is derived as the 60% at-risk-of-poverty threshold / 0.6. SILC years are survey years (income mostly refers to the previous year). The 2005-2019 and 2020+ series are separate CSO publications (`silc_break` flag at 2020).
- House price levels: CSO market-based median price exists from 2010. 2005-2009 values are back-cast with the RPPI and flagged `price_estimated`. SUPERSEDED: 1995-2004 prices are now estimated from the CSO average-price series (HSA06), anchored to 2005 (see the gap-filling section).
- Rents: RTB average rent exists from 2008 only and has no national figure. Dublin and the UNWEIGHTED mean of the other 25 counties are provided. CPI "private rents" (2003+) gives relative change only. Pre-2003 rents are missing.
- Affordability ratios use average gross earnings of one employee, not household income; they overstate burden for two-earner households. The earnings survey break (2006/2008) is marked in `earnings_survey`, so don't compare ratios across it.
- GNDI per head is based on GNI (not GNI*) and is inflated by multinational profits; personal consumption per head is the better household-side indicator at national level.
- CPI measures prices actually paid, so childcare and motor insurance falling relative to inflation reflects subsidies and market changes, not necessarily lower underlying cost. Detailed CPI starts in 2003.
- Household Budget Survey (spending shares) on PxStat only has 2015 and 2023; earlier surveys need the CSO publications.
- Not yet built: hours-of-work metrics, years to save a deposit, childcare and grocery cost levels in euro.

### Known data gaps and caveats (found in Phase 4)
- CSO SILC series start in 2004/2006. Eurostat fills 1995-2001 (ECHP; rates rounded to whole numbers, income refers to the previous year) and 2003+ (EU-SILC); 2002 is missing and the 1995-2001 / 2003+ values are not strictly comparable. The 2004-2019 and 2020+ CSO publications are separate (flagged in `silc_series`). Eurostat's Gini and S80/S20 start in 2003.
- National poverty rates for 2006-2019 are DERIVED (owner/renter rates weighted by population share) because CSO publishes no national table for those years in PxStat. They track Eurostat within 3pp (Eurostat uses a different equivalence scale: modified OECD vs CSO national scale), so don't mix the two in one chart without saying so.
- Age-group poverty and median income by age come from Eurostat (1995+, with the ECHP to EU-SILC break and 2002 missing). Age bands differ by indicator, and there is no age x tenure cross-tab, so the "30-year-old in 1995/2005/2015/2025" comparison is NOT possible with open aggregates. It needs SILC microdata (CSO Research Microdata File) or the Eurostat extraction. Age x tenure remains open.
- Earnings percentiles (DEA03) are annual earnings of employees from administrative data, 2011+; they include part-year and part-time work, so low percentiles are not "full-time pay".
- Income tax concentration (Revenue via CSO RVA01) covers assessed taxpayers by gross-income band, 2004-2018 only. Corporation tax by size band is available only for 2011-2017 ("Tax due" before 2011 is not published). Large shares from big companies are consistent with the corporation tax windfall hypothesis but this table does not name the firms or their ownership.
- Factor shares (NA014): "undistributed company profits" include profits of foreign-owned multinationals, so the profit share is inflated relative to Irish-owned business. Treat as an upper bound for domestic capital income. Employee compensation share is relative to net national product at factor cost.
- Wealth survey (HFC) covers 2018, 2020 and 2023 only, by household composition and net-wealth decile. No age or tenure cut was built yet.

### Known data gaps and caveats (found in Phase 5)
- New dwelling completions on PxStat start in 2012. For 1995-2011 only census housing stock is available (1996, 2002, 2006, 2011, 2016, 2022), so supply vs population is comparable only between censuses. Department of Housing completions (1970+) would fill this but are not on PxStat or Eurostat.
- Hospital beds: total beds changed definition between two Eurostat tables (485 to 283 per 100k at 2008/09), so only ACUTE (curative) beds are used; they match exactly across the tables for 2009-2015. Bed counts say nothing about staffing or waiting times.
- Doctors per 100k exist only for 2011-2021 and nurses have no usable Irish series, so health staffing is largely open. SUPERSEDED: NTPF waiting lists are now loaded (2014+ inpatient, 2018+ outpatient) from the NTPF open-data files.
- Unemployment: CSO standardised rate to 2014, Eurostat from 2015 (Eurostat has no Irish values 2003-2012). The two differ by about 0.5-0.7pp where they overlap, so the source is flagged per year.
- Education spend per pupil divides ALL education spending (incl. tertiary) by primary+second-level pupils, so it overstates spend per school pupil; it is named accordingly. Second-level pupils start in 1999/2000. No teacher numbers yet.
- Poverty reduction by transfers = AROP before minus after social transfers (pensions counted as income, not as transfers). It measures what the transfer system removes from poverty, not whether payments are adequate.
- Government investment is gross fixed capital formation by general government (Eurostat), deflated by CPI, not a construction-cost index, so real investment in physical terms is understated when building costs rise faster than CPI.
- Spending-vs-outcome pairs show what moved together; they do not establish that spending caused the outcome (demographics, prices and policy all change at once).

### Known data gaps and caveats (found in Phase 6)
- Tax rules were assembled from official or professional-body sources read this session, and NOTHING was filled from memory. Income tax rates, bands and credits: 1999-2002 IZA DP11495 (citing revenue.ie / budget.gov.ie) and Dept of Finance TSG 12/06; 2003-2008 TSG 12/06 and the 2005 budget summary; 2008-2021 Chartered Accountants Ireland yearly rate pages; 2022-2026 Revenue; 2027 KPMG only. VAT 1995-2026: Revenue historical VAT rates page.
- Complete net pay (income tax + USC + PRSI) exists only for 2012 onward. 1999-2010 are INCOME TAX ONLY: employee PRSI rate, health levy and income levy rates are not in any source read (the income levy 2009-2010 is noted in the rules table but not modelled). 2011 is partial (PRSI rate not stated for that year). 1995-1998 have no income tax rules at all. The engine returns no net pay for incomplete years by design.
- Confidence flags: higher rate 42% for 2003-2006 is assumed unchanged between the stated 2002 (IZA) and 2007 (TSG: 41% by 2007) values; USC band edges for 2015 and 2016 come from unlabelled source columns (EUR100k effect under EUR30); 2022 PRSI 4% is not stated; 2024-2025 PRSI rates are INFERRED from the stated 2023 and 2026 values; 2027 is announced only and from a single non-official source. Each is marked `medium` with a note in the rules file.
- Scope of the calculator: single PAYE employee, no children, standard credits only. No married, two-earner, lone-parent, age or medical-card cases yet; no pension contributions, no employee-specific reliefs, no rent credit. PRSI low-income exemption and the EUR352-424/week taper are not modelled (irrelevant above about EUR22k a year).
- Indirect tax is an ESTIMATE: net pay x consumption share (default 1.0, an upper bound because high earners save) x average VAT burden (VAT receipts / personal consumption, 2000+). Excise, motor tax, stamp duty and local charges are not included. Change `consumption_share` to test sensitivity.
- Allocation across spending is proportional to each function's share of total government spending (no earmarking, deficits ignored; 2025 uses 2024 shares; the 2012 shares are affected by bank-rescue one-offs only in 2009-2010, which are outside the complete range). "Social protection" is the largest function and includes pensions.
- Real terms use the fixed-buying-power salary (EUR100k in 2025 prices), so nominal pay rises each year; this differs from keeping EUR100k nominal. The "median employee" case uses CSO administrative earnings (2011+) and shows incomplete rows for 2011.

### Known data gaps and caveats (found in Phase 7)
- Scorecard method: each test's criterion is written in `src/irefin/scorecard.py` and shown on the page. Thresholds (e.g. 1.5x, 20%, 5 of 15) were chosen before results were computed but are judgement calls; a borderline result (H4 meets its threshold with the minimum count; H8 rests on a 1-point deprivation rise across a survey break) is flagged on the page. Verdicts say what moved together, not why.
- Current verdicts: supported H1 (GDP growth about 1.9x household consumption growth), H3, H4, H7, H8 (weakly); not supported H2a (income Gini fell), H5, S1 (mean did not pull away from median); mixed H6 and Q1; inconclusive H2b (wealth). Re-run after any data refresh.
- The standing question ("typical person vs 1995") is answered only on income, consumption and poverty. Living standards after housing costs for 1995 cannot be computed from open data.
- Peer comparison uses Eurostat PPS measures for Denmark, Netherlands, Finland, Austria, Germany, Sweden, the UK (stops around 2019/2020) and EU27. Ireland's GDP-based ratios (tax take % GDP, spending % GDP) are distorted by multinational GDP and are intentionally not charted. "Latest year" for the level comparison is 2025, which has fewer countries; the lowest EU member is about 2x Ireland's 1995 household consumption per head.
- Doctors per 100k jumps 17% between 2020 and 2021 (possible definitional change); direction of the H6 comparison is unchanged without it.
- The report loads Chart.js from cdnjs (pinned 4.4.1), so charts need internet access; all data is embedded in the page.

### Data gaps filled, and what they cost in certainty (gap-filling pass)
- House prices before 2005 are ESTIMATED. The CSO average-price series (HSA06, based on mortgage approvals) is used for growth rates only and anchored to the 2005 transaction-based level; it cannot be linked at the other end because after 2009 it stops tracking the market (its ratio to the market median ranges 0.59 to 0.81 over 2010-2016). Over 2005-2009 the CSO series and the price-index back-cast disagree by about 10% in growth, so pre-2005 levels carry at least that much uncertainty. Average-to-median is assumed stable before 2005.
- Mortgage rates: building-society rate (CSO FIM09) to 2007, Central Bank variable rate (CSO CBM02) from 2008; they agree within 0.6 points over 2003-2007. Data end in 2023 (the Central Bank file B.3.1 downloaded for 2024-2026 has not been wired in). The payment-burden series is illustrative (90% loan, 30 years, variable rate, no deposit constraint).
- ESB connections (Department of Housing) are a supply PROXY: they include long-term voids and demountables up to 2010 and run about 1.7x the CSO completion counts in 2012-2015, so they are not comparable with CSO completions and are not used in the scorecard.
- Waiting lists (NTPF open data): inpatient/day-case from 2014, outpatient from 2018 (earlier outpatient files are not published). Year-end snapshots; the file layout changes in 2021 and totals are continuous across it (tested). No national figure is published in the files, so totals are sums of hospital rows.
- Eurostat net earnings (earn_nt_net, 2000-2025) give an independent check on the tax engine. For a single person at 50%, 67%, 100%, 125% and 167% of average earnings the engine's deductions equal Eurostat's EXACTLY for 2012-2023 (this also confirmed the 2015-2016 USC bands, credits and PRSI, and led to modelling the 2012 first-EUR127-a-week PRSI exemption). For 2024-2025 Eurostat's deductions are lower by about EUR700 and EUR1,000 (equal to the Rent Tax Credit, which applies to renters and is not in this baseline) and its PRSI equals 4.1% of gross in both years, so the inferred 2024-2025 PRSI rates remain unresolved. Eurostat's own 2024-2025 NET exceeds gross at 50% of average earnings, so net is not used for those years. Eurostat's 2000-2011 figures give an effective tax and social-security rate for an average earner but not the rules, so tax rules before 2012 are still incomplete.
- Still blocked: social welfare rates 1995-2026 (gov.ie, Citizens Information and welfare.ie refuse automated access), income tax rules 1995-1998 and PRSI/levies 1999-2011 (Oireachtas, Revenue archive, gov.ie, irishstatutebook and Citizens Information all returned 403; web.archive.org is refused). Public/key-worker pay was not attempted. These need files you download (for example the Fiscal Council tax history PDF, Revenue Budget summaries and the Department of Social Protection rates tables); put them in the project folder and I will extract them.

### Tax rules and welfare rates: what the Revenue and DSP reports changed, and the caveats
- Income tax 1995-1998 is now sourced (Revenue Statistical Reports 1997 and 1999, Table IT1) in IR pounds converted to euro at 0.787564. Before 1999 allowances were deducted from income and the band applied to taxable income, so the engine has an `allowances` basis. Tax years run April to April before 2002; each is labelled by its starting year (1995 = 1995-96). The engine reproduces Revenue's own specimen-income tables (Table IT5) to within about one pound for 1997-98, 1998-99 and 1999-2000. The 2003-2006 higher rate of 42% is now stated by Revenue, no longer assumed. The exempt-income limits (a nil band for very low incomes) are not modelled, and the PRSI allowance of IR£140 in 1995-96 is included.
- Net pay 2001-2010 includes the health levy, income levy (2009-2010) and PRSI. These are DERIVED by fitting Eurostat earn_nt_net at five earnings levels (the health levy is exactly 2.00% of pay, then 4% from May 2009; PRSI is 4% above a first EUR127 a week; the income levy and the 2009 PRSI ceiling change are stated by Chartered Accountants Ireland and the Department of Finance). The engine matches Eurostat within EUR5 at 50% to 100% of average earnings, EUR40 at 125% and EUR150 at 167% (the PRSI ceiling is approximate). Because the levies were fitted to the same data, this is a consistency check, not independent proof. Health-levy exemption thresholds are only bracketed (between 50% and 67% of average earnings), so results for very low earners in 2001-2010 are less certain. 1995-2000 remain income tax only. All derived rows are marked `medium` confidence.
- Welfare rates: State Pension (Contributory) and Jobseeker's Allowance (long-term unemployment payment, the Unemployment Assistance rate before 2006) personal weekly rates 1998-2023; Child Benefit per child per month for the first child in 1998-2007 and 2014-2023 (2008-2013 not extracted). 1998-2000 are IR pounds converted to euro, and the 2001 euro table is the same rate as the 2000 report's IR pound rate (tested). Reports overlap and agree where compared. 1995-1997 and 2024-2026 are not covered, and other payments (Disability Allowance, One-Parent Family Payment) and recipient numbers were not extracted. Rates are those in force around 1 January (mid-year for 1998 to 2001), so annual averages would differ slightly in years with mid-year rises.

### Chart explanations (markers and tooltips)
- Standout movements on the report's charts carry a numbered marker with a tooltip (hover or tap) and the same text in a list under the chart. They live in `src/irefin/chart_notes.py`: numbers are computed from the processed tables, external causes link to the source that states them, and where no cause has been established the note says so (currently the 2016 jump in long hospital waits and the 2008 fall in renters' poverty rate).
- When adding a chart or refreshing data, check the notes still anchor to the right year (a test checks every note points at a real chart, series and year).

### Graph 1 callouts: why GDP per head rises so much after 2013
- The chart now carries three numbered callouts (crash 2008-2012, the 2015 step, the 2013-2025 range) with a written explanation below it and a chart of value added by sector type. Every number in the text is computed from the data; the explanations of 2015 quote the CSO (press statement 13 July 2016; national income and expenditure 2016 FAQ).
- The sustained rise is explained with the CSO's quarterly split of gross value added (table NAQ06, built as `mne_gva.csv`): sectors "dominated by foreign-owned multinational enterprises" grew about 7 times between 2013 and 2025 against about 2 times for all other sectors (current prices, so inflation of about 24% is in both), their share of value added rose from 23% to 49%, and they account for about 60% of the increase (56% after the 2015 step). This is a CSO sector classification, not a firm-level split, and it does not by itself say how much of that output is income to Irish residents; the widening GDP to GNI* gap (1.33 to 1.80) is shown as supporting context.
- This chart deflates nominal GDP by population and CPI, so its growth rates differ from the CSO's volume-based figure (the CSO's 2015 growth was 26.3%, this chart shows about 35%). GDP, GNI* and consumption per head are on the same basis, so the comparison between them is like for like.

### Corporation tax concentration: scope and caveats
- Source: Revenue's annual "Corporation Tax: payments and returns" reports (ct-analysis-2020 to ct-analysis-2026 at revenue.ie/en/corporate/documents/research/), compiled by hand into `data/curated/corporation_tax_concentration.csv` with the report URL and table on every row, and `corporation_tax_top10_cohorts.csv`. Tests check that reported shares equal amount / total, tiers nest, ownership sums to the total, and published headline statements are reproduced.
- Revenue does NOT name taxpayers, so the report shows concentration tiers (10 largest, next 90, all others) and ownership (foreign-owned multinational, Irish-owned multinational, domestic), not named companies. The 10 largest are re-chosen each year by payments, so the group changes. The page links to Irish Times analysis (19 Feb 2026) as press analysis of company accounts that names some of the biggest contributors; it was not reviewed or reproduced here.
- 2024 and 2025 exclude the one-off receipts from the CJEU Apple State-Aid ruling (net CT receipts including them were about EUR39bn in 2024). Different publishers' "top 10" shares for the same year (for example the Fiscal Council's "almost 60%" for 2024 against Revenue's 57%) were not reconciled.
- Top 10 amounts exist for 2009-2025 and totals, top 100 and ownership for 2019-2025 (2018 total only). "Top 10 groups" combine affiliated companies, so they exceed the company figure. Ownership categories are Revenue's statistical markers (see the report's footnote).

### Personal tool: scope and caveats
- Single PAYE employee, no children, standard credits only. Not modelled: couples and two-earner rules, children and lone-parent credits, self-employed (Class S PRSI, higher USC), pension contributions, age credits and the over-70 USC rate, medical-card rules, the Rent Tax Credit (so renters in 2022-2025 pay slightly more here than in practice), the PRSI low-income taper, and exempt-income limits. Tenure only changes which housing figures are emphasised.
- It inherits every caveat of the tax rules (1995-2000 income tax only; 2001-2010 levies and PRSI derived from Eurostat; some 2022-2025 PRSI inferred), which the page shows when it applies. Salaries above about EUR300,000 and very low incomes were tested for parity with the Python engine but not against external benchmarks.
- Percentiles use annual earnings of employees (2011-2025 only) and are interpolated between the 10th, 25th, 50th, 75th, 90th and 95th percentiles, so they are approximate. House prices before 2005 are estimates; rents start in 2008.
- Everything runs locally in the browser. The page loads Chart.js from cdnjs (pinned), so it needs internet access for the charts.

## Todo (ideas for later)

### Household analysis
- Household budget walk-through: typical 1995 vs typical 2025 household (pay, tax, housing, childcare, energy, transport, what is left).
- Two-income household effect: is a second earner now needed to match a 1995 single-earner living standard?
- Regional view: Dublin vs the rest, county by county (wages, rent, house prices).
- Hidden costs: private health insurance, GP fees, childcare, third-level costs, commuting, motor insurance.

### Government accounts
- Split spending three ways: people, buildings, services; one-off vs recurring; share already committed.
- Where each extra euro went: decompose growth in tax revenue since 1995 (pensions, public pay, debt interest, social protection, other).
- What the state owns and owes: debt, Sovereign Wealth Fund, pension reserve, bank-rescue costs 2008-2013 and their effect on later budgets.
- Tax expenditures: cost of reliefs and exemptions and who benefits.
- Revenue without windfalls: rebuild the budget with corporation tax at a stable level.
- Public sector pay and numbers: headcount, pay and pensions relative to population growth.

### Distribution
- Effective tax rate by income level including indirect taxes (is the system progressive in practice?).
- Transfers: what each decile receives via welfare, child benefit and services, and what remains.

### International
- Purchasing-power-adjusted comparisons that account for housing and local costs.

### Product and interaction
- Personal comparison tool: enter age, salary, household, tenure; compare with the median and with someone like you in 1995 / 2005.
- Scenario sliders (e.g. "rent had tracked wages since 2005", "corporation tax halved"), clearly labelled as illustrations.
- Timeline overlay of policy and events (Celtic Tiger, bank guarantee, bailout, Covid, inflation spike, major budgets) on every chart.
- Cause-hunting view: rank candidate drivers by how much of the change in median living standard they explain.
- Shareable charts with stable links and a source/date caption.
- Plain-language explainer beside each chart.
- CSV download for every dataset.

### Quality and trust
- "What would change my mind" note for each finding.
- Revision tracking: store data vintages and show when a figure changed.
- Independent cross-check of key figures across two sources (e.g. CSO vs Eurostat).
- Scheduled data refresh that flags when a new release shifts any conclusion.

## Social welfare, pensions, housing assistance and unemployment (added after Phase 3; fits Phase 4 and later)

Currently only **spending totals** are in the data (Eurostat COFOG function GF10, social protection: old age, sickness/disability, family/children, unemployment, housing, social exclusion). Payment rates, recipient numbers and the unemployment rate are not.

1. **Weekly payment rates, 1995 to today** (Dept of Social Protection historic rate tables and Budget documents; hand-curated, versioned, double-sourced):
   - State Pension (Contributory and Non-Contributory)
   - Jobseeker's Benefit and Allowance (and predecessors: Unemployment Benefit/Assistance)
   - Child Benefit
   - Disability, carers and other main schemes
   - Shown nominal, real (CPI) and as a share of average earnings (replacement rate).
2. **Housing assistance:**
   - Rent Supplement and HAP (Housing Assistance Payment): recipients, total spend, average payment, and rent caps vs actual market rents (RTB).
   - Social housing: waiting list (Summary of Social Housing Assessments), units delivered, and spend (COFOG GF06 housing).
   - Show what share of private rent the state subsidy covers and how it has changed.
3. **Recipients and spend:** numbers receiving each payment (DSP statistics) so spending growth can be split into "more recipients" vs "higher rates".
4. **Unemployment and the labour market:**
   - Unemployment rate (ILO, CSO Labour Force Survey / Monthly Unemployment), youth unemployment, long-term unemployment, employment rate, participation, underemployment. 1995+, with series breaks flagged (LFS redesign 1998, 2017 and later).
   - Live Register counts as a second measure.
   - Cross-check unemployment spend (COFOG GF1005) against the unemployment rate and recipient numbers.
5. **Adequacy:** weekly rates against the Minimum Essential Standard of Living (Vincentian Partnership MESL) and time-to-afford metrics, to test whether the income floor kept pace with living costs.
6. **Questions this answers:** Did welfare and pensions keep pace with wages and with essentials? How much of the housing-cost problem is the state subsidising rather than solving? Is lower unemployment translating into better living standards?

Status: not started. Known unknowns: DSP historic rate tables may only be available as PDFs or per-Budget documents.

## Todo: Governments and policy record, 1995 to present

Add a political layer to the analysis: who governed, what they said they would do, what they did, and what they did not do. It supports the hypotheses, especially #4 to #7, but it does not decide them. Findings stay data-led (principle 7): this layer shows what happened under each government and flags the policies that plausibly affected the numbers; it does not assign blame or credit on its own.

### 1. Who governed (a dated table, 1995 to present)
For every government: dates in office, Taoiseach, Tánaiste, parties in coalition or supporting (including confidence-and-supply and independents), and the key ministers (Finance, Public Expenditure, Social Protection, Housing, Health, Education). Also track Dáil seats and changes of Taoiseach mid-term.

Starting list (to be verified against Oireachtas and Dept of the Taoiseach records before use):
- 1994-97 Fine Gael / Labour / Democratic Left
- 1997-2007 Fianna Fáil / Progressive Democrats (with independent support)
- 2007-11 Fianna Fáil / Greens / Progressive Democrats (to 2008) then Fianna Fáil / Greens
- 2011-16 Fine Gael / Labour
- 2016-20 Fine Gael minority with independents, supported by Fianna Fáil (confidence and supply)
- 2020-25 Fianna Fáil / Fine Gael / Greens
- 2025- Fianna Fáil / Fine Gael with independents

Overlay each government on every time-series chart and on the money-flow view, with the Budget dates marked.

### 2. What they set out to do (promised)
For each government extract, from primary sources, the stated commitments: Programme for Government, election manifestos, and each year's Budget speech and Summary of Measures. Tag each commitment by area (tax, welfare and pensions, housing, health, education, infrastructure, public finances, migration, climate) and, wherever possible, with a measurable target (e.g. "build 50,000 social homes", "reduce waiting lists by X", "balance the budget by year Y", "reduce income tax").

### 3. What they actually did (delivered)
Record the actual policy actions and outcomes against each commitment, with data: tax-rate and band changes, welfare-rate changes per Budget, spending by function, homes delivered, waiting lists, debt and deficit outturn, major schemes launched (e.g. HAP, auto-enrolment, Help to Buy), major decisions (bank guarantee, bailout, austerity measures, water charges, windfall corporation tax treatment, sovereign wealth fund, Covid supports).

### 4. What they did not do (failed or abandoned)
Mark each commitment as: delivered, partly delivered, abandoned, reversed, delayed, or still pending. Include the target, the outturn and the gap, plus relevant independent assessments (Fiscal Council, Comptroller and Auditor General, Parliamentary Budget Office, ESRI, NESC) so the judgement does not rest on the project's opinion alone. Show failures to act too (e.g. targets missed, reports not implemented, known problems left unaddressed) where there is documentary evidence.

### 5. Highlight key items
For each government, a short "what mattered most" panel: the 3 to 5 decisions with the largest measurable effect on public finances or on living standards, ranked by evidence (euro scale, number of people affected, persistence), not by political interest. Add a cross-government "biggest turning points" timeline.

### 6. Linking to the data
- Pair each policy with the relevant series (e.g. a tax change with the tax-take series, a housing target with completions, a welfare increase with its real value and replacement rate) and show before/after, clearly labelled as association, not proof of causation.
- Control for what governments don't control: global shocks, EU rules and ECB policy, multinational profit swings, interest rates, population changes. Note lags (policy effects often show years later and can land under a different government).
- Compare government periods on a few standard measures: real median income, housing affordability, deficit/debt, tax take as % of GNI*, poverty rates, unemployment, and spending vs outcomes.

### 7. Method and neutrality
- Cite primary sources for every promise and outcome (programme documents, Budget speeches, Oireachtas debates, official statistics), with links and dates.
- Use the same template and scoring rules for every government and party, set before the analysis, and publish the rules.
- Separate the facts (promised, done, not done) from interpretation, and show uncertainty where attribution is contested.
- Note where policy was constrained or forced (troika programme 2010-13, EU fiscal rules, court rulings).

### Open questions
- Granularity: whole-of-government summaries first, or minister-level tracking (Finance, Housing, Health)?
- Scale of the policy log: key commitments only (about 10 to 20 per government), or a full manifesto-level tracker?
- How to present party-level comparisons (e.g. all governments including each party) without implying single-party responsibility in coalitions.

## Todo: Public and key-worker pay by occupation, 1995 to present

Show what typical jobs pay over time, so that the average-salary figures can be set against living costs (time-to-afford, housing affordability) for real occupations, not just the abstract median earner.

### Occupations to cover
- **Education:** primary and secondary teachers (new entrant vs top of scale), lecturers, special needs assistants.
- **Health:** staff nurses and midwives, consultants, hospital doctors (NCHD), paramedics, healthcare assistants, **GPs** (mostly self-employed, paid via GMS contracts and private fees, so shown as income from GMS capitation plus estimates).
- **Emergency and security:** Gardaí (recruit vs sergeant), firefighters, Defence Forces (private to officer), prison officers.
- **Local government and services:** bin collection (largely private contractors; local authority and private operator rates), road workers, local authority administrators, council housing staff.
- **Civil service and state:** clerical officer, executive officer, higher executive officer, principal officer, Secretary General, Taoiseach and TDs, judges.
- **Comparison jobs in the private sector:** retail, hospitality, construction trades, software engineers, financial services, using CSO earnings by sector (NACE) and occupation (ISCO) where published.

### Data to gather
- Official pay scales per year (Dept of Public Expenditure, Dept of Education, HSE, Garda, circulars, public service pay agreements: Croke Park, Haddington Road, Lansdowne Road, Public Service Agreement 2018-2020, Building Momentum, 2024 agreement), both nominal and real (CPI-adjusted).
- Recruitment, entry-point and "new entrant" pay differences (public service pay cuts and lower pay for post-2011 entrants) shown separately from incumbents.
- Pay cuts and restorations: Pension Levy and FEMPI (Financial Emergency Measures in the Public Interest) 2009 to 2013 and the unwinding afterwards, with the net effect on take-home pay.
- Allowances and premium pay (overtime, shift, on-call) where they materially change take-home pay. Flag that scale rates are not the same as average earnings.
- CSO Earnings by occupation and sector (EHECS) and the public-vs-private average earnings series; Revenue and Dept of Public Expenditure public service pay and numbers (headcount by grade).
- Pension entitlements per scheme (defined benefit vs single scheme), as they form part of total public-sector reward.

### Views and analysis
1. **Pay over time by occupation**, nominal vs real (in 1995 euro and today's euro), against the median earner.
2. **Take-home vs gross**, using the tax-rules engine to show net pay after income tax, USC and PRSI for each occupation and year.
3. **What the pay buys:** time-to-afford for rent, mortgage deposit, a house in the county where the job is, childcare, and a year of essentials. For each occupation, say whether a single earner or a couple of that occupation can afford to buy or rent.
4. **Public vs private pay gap**, adjusted for education, age and hours where data allow, and the premium or discount over time.
5. **Pay relative to the cost of living by region**, for example a teacher or nurse in Dublin vs elsewhere.
6. **Key-worker affordability:** which occupations fell behind most since 1995, and which kept pace.
7. **Public sector pay bill** (COFOG compensation of employees) split into numbers vs average pay, tying back to the government accounts.

### Caveats
- A pay scale is not average earnings: grades, increments, overtime and part-time work all affect real pay.
- Some occupations have no official series (GPs, bin collection, many contractors), so these use estimates and must be labelled as such with the method and range.
- Pay agreements and cuts differ by grade and start date, so comparisons need a defined cohort (for example "new entrant in year X").
- Occupation definitions change (ISCO revisions), and CSO earnings by occupation may only be available for some years, so series breaks need to be marked.
- Pre-2000 scale data may need to be gathered from circulars and archived agreements, so it may not be machine-readable.

## Additional priority items (agreed)

Five further analyses added to the plan. Suggested placement is in brackets; adjust as the build progresses.

1. **Ireland's price level vs the EU (Phase 3 / Phase 7).** Eurostat comparative price levels (price level indices, EU27 = 100) for the overall basket and by category: housing and rent, food, restaurants and hotels, childcare, insurance, energy, transport. Track Ireland's rank among EU countries from 1995 to now, and compare against peers (Denmark, Netherlands, Finland, Austria, UK). Tests the cost-of-living hypothesis (#4) against peers as well as against Ireland's own past. Caveat: price levels are published in a single currency basis; the euro area only begins 1999, so pre-2000 figures need care.
2. **Household debt and savings (Phase 4).** Household debt and mortgage debt per household and as a share of disposable income, debt-service burden, savings rate and deposit levels (Central Bank, CSO, Eurostat), mortgage interest rates and bank margins, and arrears. Shows whether living standards were supported by borrowing, who is exposed to rate rises, and how the picture differs for renters, owners with mortgages and outright owners.
3. **Homelessness and deprivation indicators (Phase 4).** Homeless adults and children (Department of Housing monthly reports, available from the late 2010s; earlier counts differ), food bank use where published, fuel poverty and the deprivation rate (items households go without: heating, meals, clothes), consistent poverty and at-risk-of-poverty by household type. Direct measures of hardship, not only income-based. Flag that definitions and counting methods change, and that some series start only recently.
4. **Productivity vs pay (Phase 4 / Phase 5).** Output per hour worked against real wages and compensation per employee. Use a measure adjusted for multinational distortion (domestic-sector productivity, or GNI*-based measures) and show the headline figure beside it. Tests who captured the gains from growth, linking to the profit-vs-wage-share view. Caveat: headline Irish productivity is heavily inflated by foreign-owned firms and cannot be taken at face value.
5. **Cost of delivery (Phase 5).** What Ireland pays to build things: cost per home and per square metre, construction cost indices, land and levies share of a new home's price, and unit costs for roads, rail, hospitals and schools against peers. Include major project outturns against original budgets (e.g. National Children's Hospital, MetroLink, National Broadband Plan, Dublin Port and other major projects) using Comptroller and Auditor General and Fiscal Council reports. Tests whether more spending is buying less because delivery is slow or expensive, and links to spending vs outcomes.

Status: not started. These feed hypotheses #3 to #6 and the scorecard.

## Priority: Interactive budget treemap with drill-down (core view: "The money flow")

A treemap of where government money goes, in the style of the US federal budget example: each rectangle's area is proportional to its spend, grouped by function, with colour by group. Added because it shows the whole budget at a glance.

### Behaviour
- **Zoom / drill-down:** click any rectangle to zoom into it so its children fill the view (e.g. Social protection -> Old age -> State pension). Breadcrumb trail at the top to go back up. Tiny rectangles stay clickable, and zooming gives them room to be readable.
- **Small items stay findable:** a search box and a ranked list beside the chart (largest to smallest) so items too small to label can still be located; tiny blocks show a label and value on hover or tap, and when zoomed in they get their own label.
- **Hover detail:** name, euro amount, share of the total, share of its parent, change vs previous year, per head, per household, as % of GDP and GNI*.
- **Year slider and play button:** move from 1995 to the latest year and watch rectangles grow and shrink. Option to hold the colour scale and size scale fixed so years are comparable.
- **Switchable measure:** nominal euro, real (constant) euro, per head, % of GDP / GNI*, or share of total.
- **Revenue side too:** the same treemap for where the money comes from (income tax, VAT, corporation tax, PRSI, excise, other), plus a combined view or toggle for revenue vs spending, with the deficit/surplus shown.
- **Compare mode:** two years (or two governments) side by side, or a "change" treemap colouring each block by growth vs shrinkage.
- **Underlying vs one-off:** option to exclude one-off items (e.g. bank-rescue capital transfers in 2009-2010) so they do not swamp everything else.
- **Per-taxpayer view:** link to the tax-journey tool: scale the treemap to one person's tax bill (e.g. what a EUR100k earner's tax pays for).
- **Planned vs actual:** where Budget/Estimates data exists, a toggle between what was planned in the Budget and what was spent (outturn), highlighting the biggest gaps.
- **Accessibility:** colourblind-safe palette, keyboard navigation, a table view of the same data, readable text on small screens, mobile pinch/tap-to-zoom.

### Data and hierarchy
- **Spending hierarchy (available now):** Eurostat COFOG, 10 divisions (GF01 to GF10) -> groups (e.g. GF1001 Sickness and disability, GF1002 Old age) in `cofog.csv`, 1995 onward. The `level` column already marks the hierarchy.
- **Finer detail (to add):** Irish Budget / Revised Estimates by Department and Vote, and sub-heads (expenditure.gov.ie, Databank), 2000s onward, giving individual lines such as state pension, jobseekers, HAP, school staffing, HSE budget. Needs a mapping from Votes to COFOG so the two hierarchies reconcile.
- **Revenue hierarchy:** CSO GFA03 (2000 onward) for tax types; 1995 to 1999 from Revenue/Dept of Finance.
- **Checks:** totals at each level must equal the sum of children and reconcile to the national totals (existing validation tests). Show a visible "other / unallocated" block rather than hiding gaps.

### Technical notes
- Build with D3 (d3-hierarchy treemap + zoomable treemap pattern) or Observable Plot / ECharts treemap with drill-down, fed by a static JSON hierarchy per year, with one file per year to keep load times small.
- Use a squarified layout, with a minimum size so labels do not overlap; labels on blocks below a pixel threshold appear on zoom.
- Export: download the current view as PNG/SVG and the underlying numbers as CSV.

### Caveats to show on the chart
- The budget treemap shows what government spends, not who benefits, and the allocation of one person's tax to categories is an illustration, not earmarking.
- Early COFOG years (1995 to 1997) are approximate (see known data gaps).
- Spending categories can change classification over time, so show series breaks.
