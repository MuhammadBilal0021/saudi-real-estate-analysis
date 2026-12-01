# Saudi Real Estate Market Analysis, 2020 – 2026

**SQL (DuckDB) · Python (pandas) · Power BI (DAX, star schema)**

End-to-end analysis of **1.4 million property sale transactions** published by the
Saudi Ministry of Justice, enriched with SAMA mortgage data, the GASTAT real estate
price index and REGA rental indicators. The raw government files are messy (Arabic
headers, three layouts, two date formats, 33 spellings of 13 regions, a mislabelled
quarter and double-counted portfolio deals); every cleaning rule is written in SQL,
independently validated in Python, and modelled in Power BI.

![Executive overview](images/page-1-overview.png)

## Business questions

1. Where is the money going: which regions and cities dominate the market?
2. How did the market move through 2020 – 2025, and is 2025 a slowdown?
3. Are prices really rising as fast as the raw numbers suggest?
4. Which smaller cities are emerging (low base, fast growth)?
5. How does bank mortgage lending relate to market activity?

## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Two cities hold 61% of all sales value.** Riyadh city is 43.6%, Jeddah 17.0%; Riyadh region alone is 49.9%. | [F1](docs/methodology.md#f1-two-cities-hold-61-of-all-sales-value) |
| 2 | **2024 was the peak:** value +38.8% and deals +35.8% vs 2023, SAR 279 bn in the year. | [F2](docs/methodology.md#f2-2024-was-the-peak-year) |
| 3 | **2025 cooled in activity:** value −22.6% and deals −20.9% vs 2024 (comparable quarters), while the official price index still rose 2.3%. | [F3](docs/methodology.md#f3-2025-cooled-in-activity-while-official-prices-kept-rising-slowly) |
| 4 | **The raw median price per m² is not a price index.** From 2021 to 2025 it rose 2.2× (450 → 1,000 SAR) while the official index rose 23.5%; official residential sub-indices (plots, villas, apartments) rose at most ~6% from 2020 to 2024. The jump is most likely a shift in where and what is sold, not like-for-like inflation. | [F4](docs/methodology.md#f4-the-raw-median-price-per-m-is-not-a-price-index) |
| 5 | **Emerging cities:** Muhayil Asir (+34%/yr), Taif (+31%/yr) and Rabigh (+27%/yr) lead residential price growth among lower-priced cities (2021 → 2025). | [F5](docs/methodology.md#f5-emerging-cities-muhayil-asir-taif-and-rabigh) |
| 6 | **New mortgages halved after 2021** (SAR 152.5 bn → 77.7 bn in 2023) while banks' real-estate loan book more than doubled (SAR 428 bn → 951 bn, 2020 → 2025). | [F6](docs/methodology.md#f6-mortgage-lending-halved-after-2021-while-the-loan-book-doubled) |
| 7 | **Deals are getting bigger:** deals of SAR 1M+ rose from 11.7% to 21.0% of all deals; the median deal doubled to SAR 420,000. | [F7](docs/methodology.md#f7-deals-are-getting-bigger) |

Every number above has its DAX and/or SQL query in [docs/methodology.md](docs/methodology.md)
and was checked in both Power BI and DuckDB.

## Data problems found (and fixed)

- **The file published as "2025 Q2" is a copy of 2024 Q2.** 47,211 transactions appeared twice;
  they are de-duplicated, 2025 Q2 is treated as missing, and every year-on-year measure compares
  only quarters published in both years.
- **Portfolio deals repeat the full price on every parcel row.** Counting them once removes
  **SAR 147.7 bn (~10%) of value that never changed hands.**
- 2023 Q1 uses a different layout and US-style dates; prices arrive as `"1,800,000"`, `"50000.0"`
  and `32000` depending on the quarter; regions come in 33 spellings; city names in several
  Arabic spellings.
- Outliers (7% of rows: mis-keyed areas, price per m² outside 1.5 × IQR per city/class/year) are
  **flagged, not deleted**: excluded from price medians, kept in counts and value.
- An **independent pandas recount** of the raw files matches the SQL output within 0.06% for
  all 91 year × region cells.

![Quarterly volume](images/eda_quarterly_volume.png)

## Architecture

```
 MOJ / SAMA / KAPSARC / REGA CSVs (Arabic, 45 files, 174 MB)
        │  scripts/download_data.py
        ▼
 DuckDB ── sql/01_load_raw → 02_clean_sales → 03_quality_checks → 04_dimensions → 05_facts
        │                                                         │
        │  sql/06_export                                          └── tests/ (55 pytest checks)
        ▼
 Parquet star schema ──► Power BI model (24 DAX measures, TMDL) ──► 6-page report (PBIR, built by scripts/build_report.py)
        ▲
        └── notebooks/01_explore_and_validate.ipynb  (EDA + independent pandas recount)
```

**Model:** `fact_sales` (1.4M rows) → `dim_date`, `dim_location` (region → city → district),
`dim_classification`; context facts `fact_mortgages_q`, `fact_price_index_q`, `fact_rent` joined
to `dim_date` and `dim_region`.

## Report pages

| Page | What it answers |
|---|---|
| Executive Overview | Value, deals, prices, YoY, quarterly trend, regional share, city ranking |
| Regions & Cities | Region × year price matrix, regional price change, emerging-city scatter and ranking |
| District Explorer | District-level deals and prices for any city |
| Market Segments | Residential / commercial / agricultural; deal-size mix over time |
| Financing & Macro | SAMA mortgages, bank loan book, official price index, rents |
| Data Quality & Method | Outlier flags, pipeline quality summary, caveats, sources |

| | |
|---|---|
| ![Regions](images/page-2-regions.png) | ![Districts](images/page-3-districts.png) |
| ![Segments](images/page-4-segments.png) | ![Financing](images/page-5-financing.png) |

## Rebuild it yourself

Requires Python 3.12 and Power BI Desktop (Windows).

```powershell
python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python scripts\download_data.py      # ~174 MB of source files
.venv\Scripts\python scripts\run_pipeline.py       # DuckDB → data/clean/*.parquet (~10 s)
.venv\Scripts\python -m pytest                     # 55 checks, incl. the independent recount
```

Then open `powerbi/SaudiRealEstate.pbip`, set the **DataFolder** parameter
(Transform data → Manage parameters) to your `data\clean` folder, and refresh.

## Repository layout

```
sql/          cleaning and modelling, one numbered step per file
scripts/      download, pipeline runner, validation, report generator
notebooks/    exploration + validation notebook
tests/        pytest suite (raw load, cleaning, quality rules, model, export, validation, report)
powerbi/      Power BI project: model as TMDL, report as PBIR
data/reference/  region and city name mappings (raw and clean data are rebuilt, not committed)
docs/         methodology and evidence, data dictionary, design notes
```

## Limitations

2025 Q2 is missing from the source; 2026 Q1 may be incomplete; 2023 volumes drop ~35% vs 2021
for reasons the source doesn't explain; the data has no land vs building split (except
2023 Q1–Q3), so price per m² mixes plots and built units. Details in
[docs/methodology.md](docs/methodology.md#4-limitations).

## Data sources and licence

Ministry of Justice, Real Estate General Authority (REGA), KAPSARC (GASTAT price index) and
Saudi Central Bank (SAMA) open data, published on the Saudi National Open Data Portal under the
KSA Open Data License; consolidated by
[civillizard/Saudi-Real-Estate-Data](https://github.com/civillizard/Saudi-Real-Estate-Data).
This project is independent analysis and not investment advice. Code is MIT-licensed (see `LICENSE`).
