-- 03_quality_checks.sql
-- Flag (never delete) rows that would distort prices or totals, and record a
-- quality summary that the report's Data Quality page shows.
--
-- Precedence of reasons (first match wins):
--   bulk_repeat : one multi-parcel deal published on several rows, each
--                 carrying the FULL deal price. Rows sharing (date, city,
--                 price) with price >= 10M SAR: the first keeps the value,
--                 the rest get value_sar = 0. Below 10M identical prices are
--                 genuine (developers sell identical units at one price).
--   low_price   : price <= 1,000 SAR (token / nominal transfers)
--   tiny_area   : area <= 10 m2 (mis-keyed area)
--   iqr         : price per m2 outside 1.5 x IQR within
--                 (city, classification, year); groups with >= 20 rows only.

CREATE OR REPLACE TEMP TABLE sales_bulk AS
SELECT
    *,
    price_sar >= 10000000
        AND count(*)     OVER (PARTITION BY deal_date, city_key, price_sar) > 1
        AND row_number() OVER (PARTITION BY deal_date, city_key, price_sar ORDER BY transaction_ref) > 1
        AS is_bulk_repeat
FROM clean_sales;

CREATE OR REPLACE TEMP TABLE iqr_bounds AS
SELECT
    city_key, classification_en, year(deal_date) AS yr,
    quantile_cont(price_per_m2, 0.25) AS q1,
    quantile_cont(price_per_m2, 0.75) AS q3
FROM sales_bulk
WHERE NOT is_bulk_repeat AND price_sar > 1000 AND area_m2 > 10 AND price_per_m2 IS NOT NULL
GROUP BY ALL
HAVING count(*) >= 20;

CREATE OR REPLACE TABLE sales_flagged AS
WITH reasons AS (
    SELECT
        s.* EXCLUDE (is_bulk_repeat),
        CASE
            WHEN s.is_bulk_repeat      THEN 'bulk_repeat'
            WHEN s.price_sar <= 1000   THEN 'low_price'
            WHEN s.area_m2 <= 10       THEN 'tiny_area'
            WHEN s.price_per_m2 < b.q1 - 1.5 * (b.q3 - b.q1)
              OR s.price_per_m2 > b.q3 + 1.5 * (b.q3 - b.q1) THEN 'iqr'
        END AS outlier_reason
    FROM sales_bulk s
    LEFT JOIN iqr_bounds b
      ON b.city_key = s.city_key AND b.classification_en = s.classification_en AND b.yr = year(s.deal_date)
)
SELECT
    * REPLACE (CASE WHEN outlier_reason = 'bulk_repeat' THEN NULL ELSE price_per_m2 END AS price_per_m2),
    CASE WHEN outlier_reason = 'bulk_repeat' THEN 0 ELSE price_sar END AS value_sar,
    outlier_reason IS NOT NULL AS is_outlier
FROM reasons;

CREATE OR REPLACE TABLE quality_summary AS
SELECT * FROM (VALUES
    ('raw_rows',                      (SELECT count(*) FROM raw_sales) + (SELECT count(*) FROM raw_sales_2023q1)),
    ('rejected_rows',                 (SELECT count(*) FROM clean_sales_rejects)),
    ('duplicate_refs_removed',        (SELECT count(*) FROM raw_sales) + (SELECT count(*) FROM raw_sales_2023q1)
                                      - (SELECT count(*) FROM clean_sales_rejects) - (SELECT count(*) FROM clean_sales)),
    ('clean_rows',                    (SELECT count(*) FROM clean_sales)),
    ('bulk_repeat_rows',              (SELECT count(*) FROM sales_flagged WHERE outlier_reason = 'bulk_repeat')),
    ('bulk_repeat_value_removed_sar', (SELECT sum(price_sar) FROM sales_flagged WHERE outlier_reason = 'bulk_repeat')),
    ('low_price_rows',                (SELECT count(*) FROM sales_flagged WHERE outlier_reason = 'low_price')),
    ('tiny_area_rows',                (SELECT count(*) FROM sales_flagged WHERE outlier_reason = 'tiny_area')),
    ('iqr_rows',                      (SELECT count(*) FROM sales_flagged WHERE outlier_reason = 'iqr')),
    ('outlier_rows',                  (SELECT count(*) FROM sales_flagged WHERE is_outlier)),
    ('outlier_pct',                   (SELECT round(100 * avg(is_outlier::INT), 2) FROM sales_flagged)),
    ('missing_quarter_2025_q2',       1)
) t(check_name, value);
