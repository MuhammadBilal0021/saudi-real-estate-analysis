# Data dictionary

All tables are produced by `sql/` and exported to `data/clean/<table>.parquet`.

## fact_sales — one row per MOJ sale transaction (1,397,495 rows)

| Column | Type | Meaning |
|---|---|---|
| transaction_ref | BIGINT | MOJ transaction reference (unique) |
| date_key | INTEGER | Deal date as yyyymmdd → `dim_date` |
| location_key | INTEGER | → `dim_location` (region, city, district) |
| classification_key | INTEGER | → `dim_classification` |
| property_count | INTEGER | Properties in the transaction, as published |
| price_sar | DOUBLE | Price as published (SAR) |
| value_sar | DOUBLE | Price counted once per deal: 0 on bulk-repeat rows |
| area_m2 | DOUBLE | Area as published (m²) |
| price_per_m2 | DOUBLE | price_sar / area_m2; NULL on bulk-repeat rows |
| deal_size_band | VARCHAR | <500K, 500K-1M, 1M-2M, 2M-5M, 5M-20M, 20M+ |
| deal_size_band_order | INTEGER | Sort order 1–6 |
| is_outlier | BOOLEAN | TRUE if any outlier rule fired |
| outlier_reason | VARCHAR | bulk_repeat, low_price, tiny_area, iqr, or NULL |
| property_type_ar | VARCHAR | Land / apartment / villa etc. (published only for 2023 Q1–Q3) |

## dim_date — daily calendar 2009–2026

date_key, date, year, quarter, quarter_label (`Q2 2024`), quarter_sort, quarter_start,
month, month_name, year_month, **has_sales_data** (quarter has MOJ data),
**comparable_yoy** (quarter and same quarter a year earlier both have data).

## dim_location — region → city → district (14,444 rows)

location_key, region_en, region_ar, city_key (normalised Arabic match key), city_ar,
city_en (from `data/reference/city_names.csv`), district_ar (`Other` when unspecified).

## dim_classification

Residential (سكني), Commercial (تجاري), Agricultural (زراعي), Industrial (صناعي),
Mixed (سكني تجاري), Other (أخرى).

## fact_mortgages_q — SAMA, quarterly, long format

| Column | Meaning |
|---|---|
| quarter_start | First day of the quarter |
| source_table | `12e` (bank real-estate loans outstanding) or `12f` (new residential mortgages to individuals) |
| segment | 12e: Retail / Corporate / Total; 12f: Houses / Apartments / Land / Total |
| measure | `loans_outstanding_sar_mn`, `new_finance_sar_mn`, `new_contracts` |
| value | Value in the measure's unit |

## fact_price_index_q — GASTAT real estate price index via KAPSARC

quarter_start, region_en (`Kingdom` or one of 13 regions), item, index_value,
base_year (2014 = national series 2014–2024; 2023 = regional series 2021–2025).

## fact_rent — REGA rental indicators

quarter_start, region_en, city_ar, property_type_ar, segment (Residential/Commercial),
deals, avg_rent_sar (as published; unit differs by property type).

## quality_summary

check_name, value: raw_rows, rejected_rows, duplicate_refs_removed, clean_rows,
bulk_repeat_rows, bulk_repeat_value_removed_sar, low_price_rows, tiny_area_rows,
iqr_rows, outlier_rows, outlier_pct, missing_quarter_2025_q2.
