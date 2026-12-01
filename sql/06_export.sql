-- 06_export.sql
-- Write the model tables to Parquet for Power BI (data/clean/<table>.parquet).
COPY dim_date            TO '${CLEAN}/dim_date.parquet'            (FORMAT parquet, COMPRESSION zstd);
COPY dim_location        TO '${CLEAN}/dim_location.parquet'        (FORMAT parquet, COMPRESSION zstd);
COPY dim_classification  TO '${CLEAN}/dim_classification.parquet'  (FORMAT parquet, COMPRESSION zstd);
COPY fact_sales          TO '${CLEAN}/fact_sales.parquet'          (FORMAT parquet, COMPRESSION zstd);
COPY fact_mortgages_q    TO '${CLEAN}/fact_mortgages_q.parquet'    (FORMAT parquet, COMPRESSION zstd);
COPY fact_price_index_q  TO '${CLEAN}/fact_price_index_q.parquet'  (FORMAT parquet, COMPRESSION zstd);
COPY fact_rent           TO '${CLEAN}/fact_rent.parquet'           (FORMAT parquet, COMPRESSION zstd);
COPY quality_summary     TO '${CLEAN}/quality_summary.parquet'     (FORMAT parquet, COMPRESSION zstd);
