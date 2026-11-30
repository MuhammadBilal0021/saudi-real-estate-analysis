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
