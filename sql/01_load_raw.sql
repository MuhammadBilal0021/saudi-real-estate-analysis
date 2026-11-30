-- 01_load_raw.sql
-- Load the Ministry of Justice (MOJ) quarterly sales files exactly as published.
-- Every column is read as text: types are decided in 02_clean_sales.sql, so
-- nothing is silently lost or mis-parsed at load time.

-- 24 of the 25 quarterly files share one layout (10 columns; 2023 Q2–Q3 add
-- "نوع العقار" / property type). union_by_name lines the columns up by header.
CREATE OR REPLACE TABLE raw_sales AS
SELECT * EXCLUDE (filename), regexp_extract(filename, 'MOJ-Sales-[0-9]{4}-Q[1-4]') AS source_file
FROM read_csv(
    [
        '${RAW}/moj/sales/MOJ-Sales-202[0-2]-Q*.csv*',
        '${RAW}/moj/sales/MOJ-Sales-2023-Q[2-4].csv',
        '${RAW}/moj/sales/MOJ-Sales-202[4-6]-Q*.csv*'
    ],
    header = true, delim = ',', quote = '"', all_varchar = true,
    union_by_name = true, filename = true
);

-- 2023 Q1 was published with a different layout: 13 columns, district and
-- plan number split out, US-style M/D/YYYY dates and unformatted numbers.
CREATE OR REPLACE TABLE raw_sales_2023q1 AS
SELECT * EXCLUDE (filename), regexp_extract(filename, 'MOJ-Sales-[0-9]{4}-Q[1-4]') AS source_file
FROM read_csv(
    '${RAW}/moj/sales/MOJ-Sales-2023-Q1.csv',
    header = true, delim = ',', quote = '"', all_varchar = true, filename = true
);

-- ---------------------------------------------------------------------------
-- Context data
-- ---------------------------------------------------------------------------

-- SAMA tables are Excel exports: title rows, bilingual headers, then annual,
-- quarterly ("Q1,2016,...") and monthly (Excel serial date) rows. Loaded as
-- positional text columns; the quarterly rows are picked out in 05_facts.sql.
CREATE OR REPLACE TABLE raw_sama_12e AS
SELECT * FROM read_csv('${RAW}/sama/SAMA-Table-12e.csv', header = false, all_varchar = true,
    delim = ',', quote = '"', null_padding = true, strict_mode = false,
    names = ['period', 'year', 'retail', 'corporate', 'total', 'note']);

CREATE OR REPLACE TABLE raw_sama_12f AS
SELECT * FROM read_csv('${RAW}/sama/SAMA-Table-12f.csv', header = false, all_varchar = true,
    delim = ',', quote = '"', null_padding = true, strict_mode = false,
    names = ['period', 'year', 'contracts', 'houses', 'apartments', 'land', 'total', 'note']);

-- KAPSARC real estate price indices (semicolon-delimited).
CREATE OR REPLACE TABLE raw_kapsarc_national_2014 AS
SELECT * FROM read_csv('${RAW}/kapsarc/KAPSARC-RE-Price-Index-2014base.csv', delim = ';', header = true, all_varchar = true);

CREATE OR REPLACE TABLE raw_kapsarc_regions_2023 AS
SELECT * FROM read_csv('${RAW}/kapsarc/KAPSARC-RE-Index-Regions-2023base.csv', delim = ';', header = true, all_varchar = true);

-- REGA rental indicators: 13 regional files, two header languages.
CREATE OR REPLACE TABLE raw_rega_rent AS
SELECT * EXCLUDE (filename), regexp_extract(filename, 'Rental-indicators-[^/]*$') AS source_file
FROM read_csv('${RAW}/rega/Rental-indicators-*.csv', header = true, all_varchar = true,
    union_by_name = true, filename = true);
