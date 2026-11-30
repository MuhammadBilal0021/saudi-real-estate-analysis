# Saudi Real Estate Market Analysis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn 1.44M raw Ministry of Justice sale records plus SAMA/KAPSARC/REGA context data into a validated star schema, a Power BI model and 6-page report, and a GitHub-ready write-up.

**Architecture:** Python downloads the source CSVs and runs numbered DuckDB SQL scripts that load, clean, model and export Parquet. A notebook explores the raw data and independently recounts it to validate the SQL. Power BI (built through the Power BI modeling MCP + PBIP report files) imports the Parquet.

**Tech Stack:** Python 3.12, duckdb, pandas, pyarrow, matplotlib, jupyter, pytest; Power BI Desktop (PBIP/TMDL/PBIR); git.

**Spec:** `docs/2026-12-01-design.md`

## Global Constraints

- SQL is the single source of truth for cleaning rules; Python never re-implements a cleaning rule except in the validation recount.
- Source: `https://raw.githubusercontent.com/civillizard/Saudi-Real-Estate-Data/main/` — attribute "Ministry of Justice, REGA, KAPSARC, SAMA via Saudi National Open Data Portal (KSA Open Data License), mirrored by civillizard/Saudi-Real-Estate-Data".
- Prices: medians over averages; outliers flagged (`is_outlier`), never deleted.
- Outlier rule: price ≤ 1,000 SAR OR area ≤ 10 m² OR price_per_m2 outside 1.5×IQR within (city, classification, year).
- English names for regions and cities; districts stay Arabic. Report labels in English.
- `data/raw/` and `data/clean/` are gitignored; `data/reference/` is committed.
- Never state the 2023 volume drop as a market fact without the data-collection caveat.
- All paths in Power BI go through one M parameter `DataFolder` (no hard-coded absolute paths in queries).

## Review Focus

1. 2023 Q1 file: different column names/order, `M/D/YYYY` dates, unquoted plain numbers — must land in the same clean columns as other quarters.
2. Region spellings not in `region_mapping.csv` (e.g. trailing `ه` vs `ة`, extra spaces) — every clean row must map to one of 13 regions or the build fails.
3. `.csv.gz` files (2020 Q4, 2021 Q1) and UTF-8 BOM headers — loaded exactly like plain CSVs.
4. Same transaction reference appearing in two quarterly files — counted once.
5. Power BI on another machine — changing `DataFolder` alone must make refresh work.

---

### Task 1: Project scaffold and data download

**Files:**
- Create: `.gitignore`, `requirements.txt`, `scripts/download_data.py`, `tests/test_download.py`, `data/reference/region_mapping.csv` (copied by the script)

**Interfaces:**
- Produces: `download_data.SOURCE_FILES: list[str]` (repo-relative paths); `download_data.download_all(dest: Path, force: bool = False) -> list[Path]`; raw files under `data/raw/<same relative path>`.

- [ ] **Step 1:** `git init`; `.gitignore` with `data/raw/`, `data/clean/`, `*.duckdb`, `.venv/`, `.ipynb_checkpoints/`, `powerbi/**/.pbi/localSettings.json`, `powerbi/**/.pbi/cache.abf`.
- [ ] **Step 2:** `requirements.txt`: duckdb, pandas, pyarrow, matplotlib, jupyter, pytest (pin current versions); create `.venv` and install.
- [ ] **Step 3: Write failing test** `test_source_files_cover_all_sales_quarters` — asserts `SOURCE_FILES` contains `moj/sales/MOJ-Sales-{y}-Q{q}.csv` or `.csv.gz` for every quarter 2020Q1–2026Q1 (25 files), `data/region_mapping.csv`, `sama/SAMA-Table-12e.csv`, `sama/SAMA-Table-12f.csv`, all 4 `kapsarc/KAPSARC-RE-*` files, all 13 `rega/Rental-indicators-*` files. Also `test_download_is_idempotent` with a monkeypatched fetch counting calls (second call with `force=False` fetches 0).
- [ ] **Step 4:** Run `pytest tests/test_download.py -v` → FAIL.
- [ ] **Step 5:** Implement; skip existing files unless `force`; stream to disk; copy `region_mapping.csv` into `data/reference/`.
- [ ] **Step 6:** Run tests → PASS; run `python scripts/download_data.py` → 45 files in `data/raw/`, ~170 MB.
- [ ] **Step 7:** Commit `feat: scaffold project and data download`.

### Task 2: Pipeline runner and raw load

**Files:**
- Create: `scripts/run_pipeline.py`, `sql/01_load_raw.sql`, `tests/conftest.py`, `tests/test_raw_load.py`

**Interfaces:**
- Produces: `run_pipeline.run(db_path: Path, upto: str | None = None) -> None` executes `sql/*.sql` in name order (stop after file whose prefix == `upto`); SQL may reference `${RAW}` / `${CLEAN}` / `${REF}` placeholders substituted with absolute POSIX paths. Fixture `con` in `conftest.py`: a session-scoped DuckDB connection to `data/warehouse.duckdb` after a full `run()`.
- Table `raw_sales`: every source column as VARCHAR plus `source_file VARCHAR`. Load the 24 standard-schema files with `read_csv(..., all_varchar=true, union_by_name=true, filename=true)` and 2023 Q1 separately into `raw_sales_2023q1`.

- [ ] **Step 1: Failing tests:** `test_raw_sales_row_count` (`raw_sales` + `raw_sales_2023q1` total between 1,400,000 and 1,500,000); `test_all_25_files_loaded` (25 distinct `source_file`); `test_gz_files_loaded` (rows from `2020-Q4` and `2021-Q1` > 0); `test_no_bom_in_column_names` (no column name starts with `﻿`).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: load raw MOJ sales into DuckDB`.

### Task 3: Clean sales

**Files:**
- Create: `sql/02_clean_sales.sql`, `tests/test_clean_sales.py`

**Interfaces:**
- Produces table `clean_sales(transaction_ref BIGINT, deal_date DATE, region_en VARCHAR, region_ar VARCHAR, city_ar VARCHAR, district_ar VARCHAR, classification_ar VARCHAR, property_type_ar VARCHAR /* 2023 Q1 only, else NULL */, property_count INTEGER, price_sar DOUBLE, area_m2 DOUBLE, price_per_m2 DOUBLE, source_file VARCHAR)`. Mapping of Arabic headers → these names is in a CTE per schema. District = text after the first `/` in `المدينة / الحي` (trimmed; `أخرى` → `Other`), or the `الحي` column with `حي/` prefix stripped for 2023 Q1. Dates: `try_strptime` with `%Y/%m/%d` then `%m/%d/%Y`. Numbers: `replace(x, ',', '')` then cast. Duplicates on `transaction_ref`: keep the row from the latest `source_file`.

- [ ] **Step 1: Failing tests:** `test_comma_number_parsed` (ref 32126569 → price 116187500, area 17875.0); `test_2023q1_parsed` (ref 18923186 → deal_date 2023-01-01, price 32000, area 630.0, property_type_ar `قطعة أرض`); `test_every_row_maps_to_13_regions` (0 rows with NULL `region_en`; distinct count = 13); `test_date_range` (min ≥ 2020-01-01, max ≤ 2026-03-31, 0 NULL dates); `test_no_duplicate_refs`; `test_row_loss_under_half_percent` (clean rows ≥ 99.5% of raw rows; rows dropped only for unparseable price/date, counted in a `clean_sales_rejects` table).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement; add any unmapped region variants found to `data/reference/region_mapping.csv` (committed, with a comment column `added_by_project`). **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: clean MOJ sales (types, dates, regions, dedupe)`.

### Task 4: Quality checks and outlier flag

**Files:**
- Create: `sql/03_quality_checks.sql`, `tests/test_quality.py`

**Interfaces:**
- Produces `sales_flagged` = `clean_sales` + `is_outlier BOOLEAN` + `outlier_reason VARCHAR` ('low_price' | 'tiny_area' | 'iqr' | NULL), and table `quality_summary(check_name VARCHAR, value DOUBLE)` with: raw_rows, clean_rows, rejected_rows, duplicate_refs_removed, outlier_rows, outlier_pct.

- [ ] **Step 1: Failing tests:** `test_low_price_flagged` (any row price ≤ 1000 has `outlier_reason='low_price'`); `test_iqr_rule` (for one (city, classification, year) group with ≥ 20 rows, recompute Q1/Q3 in the test and assert the flagged set matches); `test_outlier_pct_reasonable` (between 0.5% and 15% — outside means the rule is wrong, investigate before loosening); `test_quality_summary_complete` (all 6 checks present).
- [ ] **Step 2–4:** FAIL → implement (`quantile_cont` per group; groups with < 20 rows get only the fixed rules) → PASS.
- [ ] **Step 5:** Commit `feat: outlier flags and quality summary`.

### Task 5: Dimensions and sales fact

**Files:**
- Create: `sql/04_dimensions.sql`, `sql/05_facts.sql` (sales part), `data/reference/city_names.csv` (`city_ar,city_en`), `tests/test_model.py`

**Interfaces:**
- `dim_date(date_key INTEGER yyyymmdd, date DATE, year, quarter, quarter_label 'Q1 2024', quarter_start DATE, month, month_name, year_month)` 2014-01-01..2026-12-31.
- `dim_location(location_key INTEGER, region_en, region_ar, city_ar, city_en, district_ar)` unique on (region_ar, city_ar, district_ar).
- `dim_classification(classification_key INTEGER, classification_ar, classification_en)` — سكني Residential, تجاري Commercial, زراعي Agricultural, صناعي Industrial.
- `fact_sales(transaction_ref, date_key, location_key, classification_key, property_count, price_sar, area_m2, price_per_m2, deal_size_band, is_outlier, outlier_reason)`. Bands: <500K, 500K–1M, 1M–2M, 2M–5M, 5M–20M, 20M+ SAR.
- `city_names.csv`: English names for every distinct `city_ar` (generated once by transliteration/known names, reviewed for the top 30 cities by deals).

- [ ] **Step 1: Failing tests:** `test_fact_rows_equal_flagged_rows`; `test_every_fact_key_resolves` (0 orphans for each dim); `test_every_city_has_english_name`; `test_value_reconciles` (sum `price_sar` in fact = sum in `sales_flagged`).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat: star schema dimensions and sales fact`.

### Task 6: Context facts (SAMA, KAPSARC, REGA)

**Files:**
- Modify: `sql/01_load_raw.sql` (raw loads), `sql/05_facts.sql` (context facts)
- Test: `tests/test_context.py`

**Interfaces:**
- `fact_mortgages_q(quarter_start DATE, segment VARCHAR, value_sar_mn DOUBLE, source_table VARCHAR)` from SAMA 12e (bank RE loans: Retail / Corporate) and 12f (new residential mortgages by type). Parse by skipping header rows and keeping rows whose first cell is a year or year+quarter.
- `fact_price_index_q(quarter_start DATE, region_en VARCHAR, item VARCHAR, index_value DOUBLE, base_year INTEGER)` from the KAPSARC files (`;`-delimited).
- `fact_rent(quarter_start DATE, region_en VARCHAR, city_ar VARCHAR, property_type_ar VARCHAR, deals INTEGER, avg_rent_sar DOUBLE)` from REGA rental files; regions mapped via `region_mapping.csv`.

- [ ] **Step 1: Failing tests:** `test_sama_has_quarters_2015_onward` (no gaps from 2015Q1 to the latest quarter present); `test_kapsarc_general_index_kingdom` (2014 base, 2014 avg ≈ 100 ±1); `test_rent_regions_all_13`.
- [ ] **Step 2:** Inspect each SAMA file's layout in DuckDB before writing the parse (header row count differs per table). **Step 3–5:** FAIL → implement → PASS.
- [ ] **Step 6:** Commit `feat: SAMA, KAPSARC and REGA context facts`.

### Task 7: Parquet export

**Files:**
- Create: `sql/06_export.sql`, `tests/test_export.py`

**Interfaces:**
- Produces `data/clean/<table>.parquet` for: dim_date, dim_location, dim_classification, fact_sales, fact_mortgages_q, fact_price_index_q, fact_rent, quality_summary.

- [ ] **Step 1: Failing test** `test_parquet_row_counts_match` (each file's row count via `read_parquet` = table count).
- [ ] **Step 2–4:** FAIL → implement (`COPY ... (FORMAT parquet, COMPRESSION zstd)`) → PASS. Full `python scripts/run_pipeline.py` completes in < 5 min.
- [ ] **Step 5:** Commit `feat: export clean tables to Parquet`.

### Task 8: Exploration and validation notebook

**Files:**
- Create: `scripts/validate.py`, `tests/test_validate.py`, `notebooks/01_explore_and_validate.ipynb`

**Interfaces:**
- `validate.recount_raw(raw_dir: Path) -> pandas.DataFrame` columns `[year, region_en, deals, value_sar]` — pandas-only reading of raw CSVs (own number/date parsing, region mapping from the reference CSV, dedupe on ref).
- `validate.compare(recount: DataFrame, clean_dir: Path) -> DataFrame` with `[year, region_en, deals_raw, deals_clean, value_raw, value_clean, deals_diff_pct, value_diff_pct]`; clean side includes outliers (all rows), so diffs should be ≈ only the rejected rows.

- [ ] **Step 1: Failing test** `test_recount_matches_clean` — every (year, region) `deals_diff_pct` and `value_diff_pct` ≤ 0.5%.
- [ ] **Step 2–4:** FAIL → implement → PASS. A mismatch is a bug in SQL or the recount — find which, never widen the tolerance.
- [ ] **Step 5:** Notebook sections: (1) raw shape & schema differences, (2) price and area distributions (log scale) with outlier thresholds drawn, (3) quarterly volume with the 2023 drop annotated, (4) region spelling variants before/after mapping, (5) validation table from `compare()` with a pass/fail line. Run all cells; save with outputs. Charts saved to `images/eda_*.png`.
- [ ] **Step 6:** Commit `feat: EDA and independent validation notebook`.

### Task 9: Power BI semantic model

**Files:**
- Create (by user, once): `powerbi/SaudiRealEstate.pbip` via Power BI Desktop → File → Save As → .pbip, into `powerbi/`.
- Modified via MCP: the model in that file (saved to `powerbi/SaudiRealEstate.SemanticModel/definition/*.tmdl` when the user saves).

**Interfaces:**
- Consumes: Parquet files from Task 7.
- M parameter `DataFolder` (text, default absolute path to `data/clean/`); each table's partition: `Parquet.Document(File.Contents(DataFolder & "\<table>.parquet"))`.
- Relationships: fact_sales → dim_date (date_key), dim_location, dim_classification; context facts → dim_date via a `quarter_start` → `dim_date[date]` link; region-level context facts linked to a small `dim_region` (13 rows) derived in M from dim_location, and dim_location → dim_region.
- Measures (in `_Measures` table, display folders Volume / Price / Growth / Ranking / Context / Quality): Deals, Total Value (SAR bn), Median Price per m², Avg Deal Size, Deals YoY %, Value YoY %, Median Price per m² YoY %, Value YTD, Share of National Value, City Rank by Value, Price CAGR 2020–2025, Emerging City Score, Mortgage Value, Price Index YoY %, Avg Rent, Outlier Rate. All price measures filter `is_outlier = FALSE` except Outlier Rate.
- Emerging City Score: cities with ≥ 500 non-outlier deals in both 2021 and 2025, ranked by median price/m² CAGR 2021→2025 among those below the national median price/m² in 2021.

- [ ] **Step 1:** Ask the user to create and save the empty PBIP; connect via MCP to that instance (ListLocalInstances → Connect).
- [ ] **Step 2:** Create parameter, tables, relationships, mark `dim_date` as date table, sort-by columns, hide keys; refresh.
- [ ] **Step 3: Reconciliation check (test):** DAX `EVALUATE SUMMARIZECOLUMNS(dim_date[year], "d", [Deals], "v", SUM(fact_sales[price_sar]))` with outliers included must equal DuckDB `SELECT year, count(*), sum(price_sar)` from fact_sales, exactly.
- [ ] **Step 4:** Create measures with descriptions; run a DAX query exercising every measure at year × region grain — no errors, no blanks where data exists; Median Price per m² for Riyadh 2025 equals DuckDB `median(price_per_m2)` for the same non-outlier rows.
- [ ] **Step 5:** User saves in Desktop; commit `feat: Power BI semantic model`.

### Task 10: Report pages and theme

**Files:**
- Create: `powerbi/theme/saudi-re-theme.json`; Modify: `powerbi/SaudiRealEstate.Report/definition/pages/**` (PBIR).

**Interfaces:**
- Theme colours: primary deep green `#0B6E4F`, sand `#D9C7A1`, accent `#C9A227`, neutrals `#1F2933 / #52606D / #E4E7EB`, white background.
- Pages (spec §7.4): Executive Overview, Regions & Cities, District Explorer (drill-through on city), Market Segments, Financing & Macro, Data Quality & Method. Shared slicers: year range, region, classification (synced). Titles phrased as findings, filled in after Task 11 numbers are known.

- [ ] **Step 1:** Build page 1 in PBIR; user opens in Desktop and confirms it renders. If PBIR editing fails to render reliably, switch to the fallback: write `docs/report-spec.md` (visual-by-visual) and the user builds pages.
- [ ] **Step 2:** Build pages 2–6 the same way; user confirms each renders.
- [ ] **Step 3:** Check: every visual shows data with no errors at default filters and with Region = Riyadh, Year = 2023.
- [ ] **Step 4:** Export screenshots of each page to `images/page-N-*.png`.
- [ ] **Step 5:** Commit `feat: 6-page report and theme`.

### Task 11: Findings and README

**Files:**
- Create: `README.md`, `docs/data-dictionary.md`, `docs/methodology.md`, `LICENSE` (MIT for code) + attribution section.

- [ ] **Step 1:** Run DAX queries for each candidate finding; keep 5–7 that are clear and true. Record each finding with the query that proves it in `docs/methodology.md`.
- [ ] **Step 2:** README: title, one-paragraph summary, business questions, architecture diagram (raw → SQL → Parquet → Power BI), key findings with numbers + screenshots, limitations (incl. 2023 caveat, no land/building split), how to rebuild (3 commands), skills shown, attribution.
- [ ] **Step 3: Check:** every number in README appears in `methodology.md` with its query; re-run those queries → identical.
- [ ] **Step 4:** Update report titles with final findings; re-export screenshots.
- [ ] **Step 5:** Commit `docs: findings, README, methodology`. Publishing to GitHub only after the user says so.
