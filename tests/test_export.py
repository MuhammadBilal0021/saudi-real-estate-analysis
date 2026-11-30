from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TABLES = ["dim_date", "dim_location", "dim_classification", "fact_sales",
          "fact_mortgages_q", "fact_price_index_q", "fact_rent", "quality_summary"]


@pytest.mark.parametrize("table", TABLES)
def test_parquet_row_counts_match(con, table):
    path = (ROOT / "data" / "clean" / f"{table}.parquet").as_posix()
    assert con.execute(f"select count(*) from read_parquet('{path}')").fetchone()[0] == \
        con.execute(f"select count(*) from {table}").fetchone()[0]
