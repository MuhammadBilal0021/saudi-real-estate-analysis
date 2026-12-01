-- 05_facts.sql
-- Fact tables. fact_sales: one row per MOJ sale transaction.

CREATE OR REPLACE TABLE fact_sales AS
SELECT
    s.transaction_ref,
    (year(s.deal_date) * 10000 + month(s.deal_date) * 100 + day(s.deal_date))::INTEGER AS date_key,
    l.location_key,
    c.classification_key,
    s.property_count,
    s.price_sar,
    s.value_sar,           -- price counted once per deal (0 on bulk-repeat rows)
    s.area_m2,
    s.price_per_m2,
    CASE
        WHEN s.price_sar <   500000 THEN '<500K'
        WHEN s.price_sar <  1000000 THEN '500K-1M'
        WHEN s.price_sar <  2000000 THEN '1M-2M'
        WHEN s.price_sar <  5000000 THEN '2M-5M'
        WHEN s.price_sar < 20000000 THEN '5M-20M'
        ELSE '20M+'
    END AS deal_size_band,
    CASE
        WHEN s.price_sar <   500000 THEN 1
        WHEN s.price_sar <  1000000 THEN 2
        WHEN s.price_sar <  2000000 THEN 3
        WHEN s.price_sar <  5000000 THEN 4
        WHEN s.price_sar < 20000000 THEN 5
        ELSE 6
    END AS deal_size_band_order,
    s.is_outlier,
    s.outlier_reason,
    s.property_type_ar     -- only published for 2023 Q1-Q3
FROM sales_flagged s
JOIN dim_location l
  ON l.region_en = s.region_en AND l.city_key = s.city_key AND l.district_ar = s.district_ar
JOIN dim_classification c
  ON c.classification_en = s.classification_en;

-- ---------------------------------------------------------------------------
-- Context facts (quarterly)
-- ---------------------------------------------------------------------------

-- SAMA: bank real estate loans outstanding (12e) and new residential
-- mortgages for individuals (12f). Long format: one value per measure.
CREATE OR REPLACE TABLE fact_mortgages_q AS
WITH q12e AS (
    SELECT make_date(try_cast(trim(year) AS INTEGER), (try_cast(substr(trim(period), 2, 1) AS INTEGER) - 1) * 3 + 1, 1) AS quarter_start, *
    FROM raw_sama_12e WHERE regexp_full_match(trim(period), 'Q[1-4]') AND regexp_full_match(trim(year), '[0-9]{4}')
),
q12f AS (
    SELECT make_date(try_cast(trim(year) AS INTEGER), (try_cast(substr(trim(period), 2, 1) AS INTEGER) - 1) * 3 + 1, 1) AS quarter_start, *
    FROM raw_sama_12f WHERE regexp_full_match(trim(period), 'Q[1-4]') AND regexp_full_match(trim(year), '[0-9]{4}')
)
SELECT quarter_start, '12e' AS source_table, segment, 'loans_outstanding_sar_mn' AS measure, try_cast(v AS DOUBLE) AS value
FROM q12e UNPIVOT (v FOR segment IN (retail AS 'Retail', corporate AS 'Corporate', total AS 'Total'))
UNION ALL
SELECT quarter_start, '12f', 'Total', 'new_contracts', try_cast(contracts AS DOUBLE) FROM q12f
UNION ALL
SELECT quarter_start, '12f', segment, 'new_finance_sar_mn', try_cast(v AS DOUBLE)
FROM q12f UNPIVOT (v FOR segment IN (houses AS 'Houses', apartments AS 'Apartments', land AS 'Land', total AS 'Total'));

-- KAPSARC price indices: national 2014=100 series (2014-2024) and regional
-- 2023=100 series (2021-2025). Only index levels; growth is computed in DAX.
CREATE OR REPLACE TABLE fact_price_index_q AS
SELECT
    make_date(year::INTEGER, (substr(quarter, 2, 1)::INTEGER - 1) * 3 + 1, 1) AS quarter_start,
    'Kingdom'                AS region_en,
    indicator                AS item,
    value::DOUBLE            AS index_value,
    2014                     AS base_year
FROM raw_kapsarc_national_2014
WHERE periodicity = 'Quarterly'
UNION ALL
SELECT
    make_date(year::INTEGER, (substr(quarter, 2, 1)::INTEGER - 1) * 3 + 1, 1),
    CASE city
        WHEN 'Total'     THEN 'Kingdom'
        WHEN 'Aseer'     THEN 'Asir'
        WHEN 'Tabouk'    THEN 'Tabuk'
        WHEN 'Al Qaseem' THEN 'Qassim'
        ELSE city
    END,
    'General index',
    value::DOUBLE,
    2023
FROM raw_kapsarc_regions_2023
WHERE periodicity = 'Quarterly' AND measure = 'Index';

-- REGA rental indicators by city and property type. "average" is kept as
-- published; its unit differs by property type (see docs/methodology.md).
CREATE OR REPLACE TABLE fact_rent AS
WITH r AS (
    SELECT
        try_cast(coalesce("السنة", year) AS INTEGER)              AS yr,
        try_cast(coalesce("الربع", quarter) AS INTEGER)           AS qtr,
        trim(coalesce("المنطقة", region_ar))                      AS region_raw,
        trim(coalesce("المدينة", city_ar))                        AS city_ar,
        trim(coalesce("نوع العقار", Category))                    AS property_type_ar,
        try_cast(coalesce("مجموع الصفقات", total_deals) AS INTEGER) AS deals,
        try_cast(coalesce("المتوسط", average) AS DOUBLE)          AS avg_rent_sar,
        source_file
    FROM raw_rega_rent
)
SELECT
    make_date(r.yr, (r.qtr - 1) * 3 + 1, 1) AS quarter_start,
    m.region_en,
    r.city_ar,
    r.property_type_ar,
    CASE WHEN r.property_type_ar LIKE '%سكني%' THEN 'Residential' ELSE 'Commercial' END AS segment,
    r.deals,
    r.avg_rent_sar,
    r.source_file
FROM r
LEFT JOIN region_keys m ON m.region_key = region_key(r.region_raw);
