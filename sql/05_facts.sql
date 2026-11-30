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
