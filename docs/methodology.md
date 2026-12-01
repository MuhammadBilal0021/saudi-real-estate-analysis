# Methodology and evidence

Every number in the README is listed here with the query that produces it.
DAX queries run against the Power BI model (`powerbi/SaudiRealEstate.pbip`);
SQL queries run against `data/warehouse.duckdb` after `python scripts/run_pipeline.py`.
Where both are shown, they return the same value.

## 1. Pipeline

| Step | File | What it does |
|---|---|---|
| Download | `scripts/download_data.py` | Fetches the 45 source files (~174 MB) from the open-data mirror |
| Load | `sql/01_load_raw.sql` | Reads every CSV as text (no silent type coercion); 2023 Q1 loaded separately (different layout) |
| Clean | `sql/02_clean_sales.sql` | Numbers with thousands separators → DOUBLE; `YYYY/MM/DD` and `M/D/YYYY` dates; 33 region spellings → 13 regions; Arabic spelling variants (ة/ه, ى/ي, أ/إ/آ/ا, "مدينة" prefix) merged; one row per transaction reference; unusable rows kept in `clean_sales_rejects` |
| Flag | `sql/03_quality_checks.sql` | Outlier flags (never deletes) + `quality_summary` |
| Model | `sql/04_dimensions.sql`, `sql/05_facts.sql` | Star schema: `dim_date`, `dim_location`, `dim_classification`, `fact_sales`; context facts from SAMA, KAPSARC, REGA |
| Export | `sql/06_export.sql` | Parquet files for Power BI |
| Validate | `scripts/validate.py`, `notebooks/01_explore_and_validate.ipynb` | Independent pandas recount of the raw files vs the clean output |
| Report | `scripts/build_report.py` | Generates the 6 report pages and theme (PBIR) as code |

Row counts (from `quality_summary`): 1,444,719 raw rows → 13 rejected (blank lines) →
47,211 duplicate references removed → **1,397,495 clean transactions**.

## 2. Data problems found and how they were handled

| Problem | Evidence | Handling |
|---|---|---|
| The file published as **2025 Q2 contains the 2024 Q2 deals** | Its dates run 2024-04-01 → 2024-06-30; 47,211 references appear in both files | De-duplicate on reference (later copy kept: a handful carry corrected values). 2025 Q2 is a gap; `dim_date.comparable_yoy` makes year-on-year measures compare only quarters published in both years |
| **Multi-parcel deals repeat the whole price on every parcel row** | e.g. one SAR 31.8 bn Riyadh deal on two rows; one SAR 13.0 bn deal on many rows (2020) | Rows sharing (date, city, price) with price ≥ SAR 10M: first row keeps the value, others get `value_sar = 0`. Removes **SAR 147.7 bn** of double-counted value. Below 10M identical prices are genuine (developers sell identical units at one price) |
| Three file layouts | 2023 Q1: 13 columns, `M/D/YYYY`; 2023 Q2–Q3: extra property-type column | Separate parse per layout, unioned by name |
| Region spelling variants | 33 variants (e.g. `منطقة مكة المكرمه` / `منطقة مكة المكرمة`) | `data/reference/region_mapping.csv` |
| City spelling variants | `جده` / `جدة`, `مدينة المدينة المنورة` / `المدينة المنورة` | Normalised match key; most frequent spelling displayed |
| Extreme price per m² | Values from < 1 to > 1,000,000 SAR/m² | Outlier flag: area ≤ 10 m², or outside 1.5 × IQR within (city, class, year). 6.99% of rows. Price measures exclude them; counts and value include them |

Validation: the pandas recount matches the SQL output for all 91 year × region
cells within 0.03% (deals) and 0.06% (value). The only differences are four 2024
cells where re-published 2024 Q2 deals carry corrected values. See notebook §5.

## 3. Findings and the queries behind them

### F1. Two cities hold 61% of all sales value

Riyadh city 43.6%, Jeddah 17.0%; Riyadh region 49.9% (2020 – Q1 2026).

```dax
EVALUATE ROW(
  "riyadh_city", CALCULATE([Share of National Value], dim_location[city_en] = "Riyadh"),
  "jeddah_city", CALCULATE([Share of National Value], dim_location[city_en] = "Jeddah"),
  "riyadh_region", CALCULATE([Share of National Value], dim_region[region_en] = "Riyadh"))
```
```sql
SELECT sum(value_sar) FILTER (l.city_en = 'Riyadh') / sum(value_sar)
FROM fact_sales f JOIN dim_location l USING (location_key);   -- 0.4365
```

### F2. 2024 was the peak year

Value +38.8% and deals +35.8% vs 2023 (comparable quarters); SAR 279.0 bn in 2024.

```dax
EVALUATE ROW("value_yoy", CALCULATE([Value YoY %], dim_date[year] = 2024),
             "deals_yoy", CALCULATE([Deals YoY %], dim_date[year] = 2024),
             "value_bn",  CALCULATE([Total Value (SAR bn)], dim_date[year] = 2024))
```

### F3. 2025 cooled in activity while official prices kept rising slowly

On comparable quarters (Q1, Q3, Q4): value −22.6%, deals −20.9%. The official
GASTAT price index (2023 = 100) was still +2.3% in 2025. Prices are judged by the
index, not by the raw median (see F4).

```dax
EVALUATE ROW("value_yoy", CALCULATE([Value YoY %], dim_date[year] = 2025),
             "deals_yoy", CALCULATE([Deals YoY %], dim_date[year] = 2025),
             "index_yoy", CALCULATE([Price Index YoY %], dim_date[year] = 2025))
```

### F4. The raw median price per m² is not a price index

Same window on both sides (2021 → 2025): the median residential price per m² rose
from 450 to 1,000 SAR (2.2×), while the official general index rose from 84.7 to
104.6 (+23.5%). The official residential sub-indices (2014 = 100) moved even less
from 2020 to 2024: residential +6.6%, plots +5.9%, apartments +5.1%, villas −2.4%,
while the raw residential median went from 340 to 1,000 SAR over the same years.

No official sub-type rose anywhere near as fast as the raw median, so the jump is
**most likely a shift in where and what is sold** (for example more sales in pricier
urban districts or serviced plots) rather than like-for-like inflation. The MOJ data
has no land vs building split, so the exact mix cannot be measured here. Raw medians
are therefore used to compare places and segments within a period, not as a price trend.

```dax
DEFINE MEASURE _Measures[Sub14] = CALCULATE ( AVERAGE ( fact_price_index_q[index_value] ),
    fact_price_index_q[base_year] = 2014, fact_price_index_q[region_en] = "Kingdom" )
EVALUATE ADDCOLUMNS ( FILTER ( VALUES ( dim_date[year] ), dim_date[year] IN { 2020, 2021, 2024, 2025 } ),
  "res_median", CALCULATE ( [Median Price per m²], dim_classification[classification_en] = "Residential" ),
  "general_2023base", [Price Index (2023=100)],
  "residential_2014base", CALCULATE ( [Sub14], fact_price_index_q[item] = "Residential" ),
  "plot_2014base", CALCULATE ( [Sub14], fact_price_index_q[item] = "Residential: Plot" ),
  "villa_2014base", CALCULATE ( [Sub14], fact_price_index_q[item] = "Residential: Villa" ),
  "apartment_2014base", CALCULATE ( [Sub14], fact_price_index_q[item] = "Residential: Apartment" ) )
```
```sql
SELECT date_key // 10000 AS yr, median(price_per_m2)
FROM fact_sales WHERE NOT is_outlier AND classification_key = 1
  AND date_key // 10000 IN (2020, 2021, 2025) GROUP BY 1;      -- 339.69, 450.0, 1000.0
```

### F5. Emerging cities: Muhayil Asir, Taif and Rabigh

Among cities with ≥ 500 clean residential deals in both 2021 and 2025 and a 2021
median below the national median, residential price per m² grew fastest in
Muhayil Asir (+34.0%/yr), Taif (+31.3%/yr) and Rabigh (+26.5%/yr), 2021 → 2025.
(Same mix caveat as F4 applies within each city.)

```dax
EVALUATE TOPN(10,
  FILTER(ADDCOLUMNS(VALUES(dim_location[city_en]), "score", [Emerging City Score]), NOT ISBLANK([score])),
  [score], DESC)
```

### F6. Mortgage lending halved after 2021, while the loan book doubled

New residential mortgages to individuals: SAR 152.5 bn (2021) → 77.7 bn (2023, −49%)
→ 80.4 bn (2025). Bank real-estate loans outstanding: SAR 428 bn (end 2020) → 951 bn
(end 2025). Source: SAMA tables 12e and 12f.

```dax
EVALUATE ROW(
  "new_2021", CALCULATE([New Mortgage Finance (SAR bn)], dim_date[year] = 2021),
  "new_2023", CALCULATE([New Mortgage Finance (SAR bn)], dim_date[year] = 2023),
  "new_2025", CALCULATE([New Mortgage Finance (SAR bn)], dim_date[year] = 2025),
  "stock_2020", CALCULATE([Bank RE Loans Outstanding (SAR bn)], dim_date[year] = 2020),
  "stock_2025", CALCULATE([Bank RE Loans Outstanding (SAR bn)], dim_date[year] = 2025))
```

### F7. Deals are getting bigger

Share of deals of SAR 1M or more: 11.7% (2020) → 21.0% (2025). Median deal price
(outliers excluded): SAR 200,000 → 420,000.

```dax
EVALUATE ROW(
  "share_2020", DIVIDE(CALCULATE([Deals], dim_date[year] = 2020, fact_sales[deal_size_band_order] >= 3), CALCULATE([Deals], dim_date[year] = 2020)),
  "share_2025", DIVIDE(CALCULATE([Deals], dim_date[year] = 2025, fact_sales[deal_size_band_order] >= 3), CALCULATE([Deals], dim_date[year] = 2025)),
  "median_2020", CALCULATE([Median Deal Price (SAR)], dim_date[year] = 2020),
  "median_2025", CALCULATE([Median Deal Price (SAR)], dim_date[year] = 2025))
```
```sql
SELECT date_key // 10000, avg((price_sar >= 1000000)::INT)
FROM fact_sales WHERE date_key // 10000 IN (2020, 2025) GROUP BY 1;   -- 0.1172, 0.2103
```

### Context numbers

Residential is 85.4% of deals but 62.4% of value; 7.0% of rows are flagged as outliers.

## 4. Limitations

- **2025 Q2 is missing** from the published data; annual 2025 totals cover three quarters.
- **2023 volumes** fall ~35% vs 2021. It may be a real slowdown or a change in data collection; the source doesn't say.
- **2026 Q1** has about half the deals of 2025 Q1 and may be incomplete.
- **No land vs building split** (except 2023 Q1–Q3), so price per m² mixes plots and built units (see F4).
- **REGA rent "average"** units differ by property type; only residential rents are shown, as published.
- Transaction references can't link one property across sales, so there's no resale or lifecycle analysis.
