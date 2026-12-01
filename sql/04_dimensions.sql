-- 04_dimensions.sql
-- Dimension tables for the star schema.

-- Calendar 2009-2026 (SAMA loan data starts in 2009, sales in 2020).
-- has_sales_data = false for quarters with no MOJ sales file (2025 Q2 is
-- missing from the source: its published file repeats 2024 Q2).
CREATE OR REPLACE TABLE dim_date AS
WITH days AS (
    SELECT d::DATE AS date FROM range(DATE '2009-01-01', DATE '2027-01-01', INTERVAL 1 DAY) t(d)
),
sales_quarters AS (
    SELECT DISTINCT date_trunc('quarter', deal_date)::DATE AS quarter_start FROM clean_sales
)
SELECT
    (year(date) * 10000 + month(date) * 100 + day(date))::INTEGER  AS date_key,
    date,
    year(date)                                                    AS year,
    quarter(date)                                                 AS quarter,
    'Q' || quarter(date) || ' ' || year(date)                     AS quarter_label,
    (year(date) * 10 + quarter(date))::INTEGER                    AS quarter_sort,
    date_trunc('quarter', date)::DATE                             AS quarter_start,
    month(date)                                                   AS month,
    strftime(date, '%b')                                          AS month_name,
    strftime(date, '%Y-%m')                                       AS year_month,
    date_trunc('quarter', date)::DATE IN (SELECT quarter_start FROM sales_quarters) AS has_sales_data,
    -- The most recent published quarter is provisional: the latest MOJ file
    -- (2026 Q1) holds about half the deals of the same quarter a year earlier
    -- and may be incomplete.
    date_trunc('quarter', date)::DATE = (SELECT max(quarter_start) FROM sales_quarters) AS is_provisional,
    -- Year-on-year growth is only fair when this quarter AND the same quarter
    -- a year earlier both have sales data (2025 Q2 is missing in the source),
    -- and this quarter is not provisional.
    date_trunc('quarter', date)::DATE IN (SELECT quarter_start FROM sales_quarters)
        AND (date_trunc('quarter', date) - INTERVAL 1 YEAR)::DATE IN (SELECT quarter_start FROM sales_quarters)
        AND date_trunc('quarter', date)::DATE < (SELECT max(quarter_start) FROM sales_quarters)
        AS comparable_yoy
FROM days;

-- Region -> city -> district. English names for regions (mapping file) and
-- cities (data/reference/city_names.csv); districts stay in Arabic.
CREATE OR REPLACE TABLE dim_location AS
WITH city_en AS (
    SELECT city_key(city_ar) AS city_key, city_en
    FROM read_csv('${REF}/city_names.csv', header = true, all_varchar = true)
),
places AS (
    SELECT DISTINCT region_en, region_ar, city_key, city_ar, district_ar FROM clean_sales
)
SELECT
    row_number() OVER (ORDER BY p.region_en, p.city_key, p.district_ar)::INTEGER AS location_key,
    p.region_en,
    p.region_ar,
    p.city_key,
    p.city_ar,
    c.city_en,
    p.district_ar
FROM places p
LEFT JOIN city_en c USING (city_key);

CREATE OR REPLACE TABLE dim_classification AS
SELECT
    row_number() OVER (ORDER BY sort_order)::INTEGER AS classification_key,
    classification_en, classification_ar, sort_order
FROM (VALUES
    ('Residential',  'سكني',        1),
    ('Commercial',   'تجاري',       2),
    ('Agricultural', 'زراعي',       3),
    ('Industrial',   'صناعي',       4),
    ('Mixed',        'سكني تجاري',  5),
    ('Other',        'أخرى',        6)
) t(classification_en, classification_ar, sort_order);
