-- 02_clean_sales.sql
-- Turn the raw text tables into one typed, de-duplicated sales table.
--
-- Rules (each one is checked in tests/test_clean_sales.py):
--   * Prices/areas: strip thousands commas ("1,800,000"), cast to DOUBLE.
--     2023 Q2-Q3 publish "50000.0" and 2023 Q1 plain "32000" - same rule works.
--   * Dates: YYYY/MM/DD in the standard files, M/D/YYYY in 2023 Q1.
--   * District: text after the first "/" in "city / district"; 2023 Q1 has its
--     own column prefixed with "حي/". "أخرى" (other) becomes 'Other'.
--   * Region: 33 spelling variants -> 13 regions via data/reference/region_mapping.csv.
--   * City/district spellings (ة/ه, ى/ي, أ/إ/آ/ا) are merged on a normalised
--     key; the most frequent spelling is kept for display.
--   * Duplicates: one row per transaction reference. The published 2025-Q2
--     file repeats the 2024-Q2 deals, so 2025 Q2 is a gap in the source data.
--   * Rows without a usable reference, date, price or region go to
--     clean_sales_rejects with a reason - never silently dropped.

-- Normalised Arabic match key: unify letter variants, drop tatweel, squeeze spaces.
CREATE OR REPLACE MACRO ar_key(s) AS
    regexp_replace(translate(replace(trim(s), 'ـ', ''), 'ةىأإآ', 'هيااا'), '\s+', ' ', 'g');

-- City key additionally drops a leading "مدينة " ("city of"): 'مدينة المدينة المنورة' = 'المدينة المنورة'.
CREATE OR REPLACE MACRO city_key(s) AS regexp_replace(ar_key(s), '^مدينه ', '');

CREATE OR REPLACE TABLE region_map AS
SELECT DISTINCT trim(variant) AS variant, canonical_ar AS region_ar, canonical_en AS region_en
FROM read_csv('${REF}/region_mapping.csv', header = true, all_varchar = true);

-- Region match key: normalised letters and no "region" prefix (منطقة / المنطقة),
-- so spellings that are not in the mapping file yet (e.g. 'منطقه الرياض',
-- 'الشرقيه') still resolve. A region that still doesn't match is rejected
-- with reason 'unknown_region', and a test requires that count to be zero.
CREATE OR REPLACE MACRO region_key(s) AS regexp_replace(ar_key(s), '^(المنطقه|منطقه)\s+', '');

CREATE OR REPLACE TABLE region_keys AS
SELECT DISTINCT region_key(name) AS region_key, region_en, region_ar
FROM (SELECT variant AS name, region_en, region_ar FROM region_map
      UNION ALL SELECT region_ar, region_en, region_ar FROM region_map);

CREATE OR REPLACE TEMP TABLE sales_unioned AS
SELECT
    trim("الرقم المرجعي للصفقة")                                        AS ref_text,
    trim("المنطقة")                                                      AS region_raw,
    trim("المدينة")                                                      AS city_raw,
    trim(regexp_extract("المدينة / الحي", '^[^/]*/(.*)$', 1))            AS district_raw,
    try_strptime(trim("تاريخ الصفقة ميلادي"), '%Y/%m/%d')::DATE          AS deal_date,
    trim("تصنيف العقار")                                                 AS classification_ar,
    nullif(trim("نوع العقار"), '')                                       AS property_type_ar,
    try_cast(trim("عدد العقارات") AS INTEGER)                            AS property_count,
    try_cast(replace(trim("السعر"), ',', '') AS DOUBLE)                  AS price_sar,
    try_cast(replace(trim("المساحة"), ',', '') AS DOUBLE)                AS area_m2,
    source_file
FROM raw_sales
UNION ALL BY NAME
SELECT
    trim("رقم مرجعي")                                                    AS ref_text,
    trim("المنطقة")                                                      AS region_raw,
    trim("المدينة")                                                      AS city_raw,
    trim(regexp_replace(trim("الحي"), '^حي\s*/\s*', ''))                 AS district_raw,
    try_strptime(trim("التاريخ"), '%m/%d/%Y')::DATE                      AS deal_date,
    trim("تصنيف العقار")                                                 AS classification_ar,
    nullif(trim("نوع العقار"), '')                                       AS property_type_ar,
    try_cast(trim("عدد العقارات") AS INTEGER)                            AS property_count,
    try_cast(replace(trim("السعر بالريال السعودي"), ',', '') AS DOUBLE) AS price_sar,
    try_cast(replace(trim("المساحة"), ',', '') AS DOUBLE)                AS area_m2,
    source_file
FROM raw_sales_2023q1;

CREATE OR REPLACE TEMP TABLE sales_checked AS
SELECT
    u.*,
    try_cast(u.ref_text AS BIGINT) AS transaction_ref,
    m.region_ar,
    m.region_en,
    CASE
        WHEN try_cast(u.ref_text AS BIGINT) IS NULL THEN 'missing_reference'
        WHEN u.deal_date IS NULL                    THEN 'bad_date'
        WHEN u.price_sar IS NULL                    THEN 'bad_price'
        WHEN m.region_en IS NULL                    THEN 'unknown_region'
    END AS reject_reason
FROM sales_unioned u
LEFT JOIN region_keys m ON m.region_key = region_key(u.region_raw);

CREATE OR REPLACE TABLE clean_sales_rejects AS
SELECT * FROM sales_checked WHERE reject_reason IS NOT NULL;

-- Keep one row per reference; the latest-published file wins. Nearly all
-- duplicates are identical; a handful of the 2024-Q2 deals re-published in
-- the '2025-Q2' file carry corrected values, and the later copy is kept.
CREATE OR REPLACE TEMP TABLE sales_dedup AS
SELECT *
FROM sales_checked
WHERE reject_reason IS NULL
QUALIFY row_number() OVER (PARTITION BY transaction_ref ORDER BY source_file DESC) = 1;

-- Display spelling = most frequent raw spelling per normalised key.
CREATE OR REPLACE TEMP TABLE city_display AS
SELECT city_key, arg_max(city_raw, n) AS city_ar
FROM (SELECT city_key(city_raw) AS city_key, city_raw, count(*) AS n FROM sales_dedup GROUP BY ALL)
GROUP BY city_key;

CREATE OR REPLACE TEMP TABLE district_display AS
SELECT city_key, district_key, arg_max(district_raw, n) AS district_ar
FROM (
    SELECT city_key(city_raw) AS city_key, ar_key(district_raw) AS district_key, district_raw, count(*) AS n
    FROM sales_dedup GROUP BY ALL
)
GROUP BY city_key, district_key;

CREATE OR REPLACE TABLE clean_sales AS
SELECT
    s.transaction_ref,
    s.deal_date,
    s.region_en,
    s.region_ar,
    city_key(s.city_raw)                                       AS city_key,
    c.city_ar,
    CASE WHEN coalesce(ar_key(s.district_raw), '') IN ('', ar_key('أخرى'))
         THEN 'Other' ELSE d.district_ar END                 AS district_ar,
    s.classification_ar,
    CASE s.classification_ar
        WHEN 'سكني'       THEN 'Residential'
        WHEN 'تجاري'      THEN 'Commercial'
        WHEN 'زراعي'      THEN 'Agricultural'
        WHEN 'صناعي'      THEN 'Industrial'
        WHEN 'سكني تجاري' THEN 'Mixed'
        ELSE 'Other'
    END                                                      AS classification_en,
    s.property_type_ar,
    coalesce(s.property_count, 1)                            AS property_count,
    s.price_sar,
    s.area_m2,
    CASE WHEN s.area_m2 > 0 THEN s.price_sar / s.area_m2 END AS price_per_m2,
    s.source_file
FROM sales_dedup s
JOIN city_display c     ON c.city_key = city_key(s.city_raw)
JOIN district_display d ON d.city_key = city_key(s.city_raw) AND d.district_key = ar_key(s.district_raw);
