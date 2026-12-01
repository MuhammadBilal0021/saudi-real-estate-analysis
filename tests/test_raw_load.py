from conftest import scalar


def test_raw_sales_row_count(con):
    n = scalar(con, "select (select count(*) from raw_sales) + (select count(*) from raw_sales_2023q1)")
    assert 1_400_000 <= n <= 1_500_000, n


def test_all_25_files_loaded(con):
    n = scalar(con, """
        select count(distinct source_file) from (
            select source_file from raw_sales union all select source_file from raw_sales_2023q1)""")
    assert n == 25


def test_gz_files_loaded(con):
    for q in ("2020-Q4", "2021-Q1"):
        assert scalar(con, f"select count(*) from raw_sales where source_file like '%{q}%'") > 0, q


def test_no_bom_in_column_names(con):
    for t in ("raw_sales", "raw_sales_2023q1"):
        cols = [r[0] for r in con.execute(f"describe {t}").fetchall()]
        assert not any(c.startswith("\ufeff") for c in cols), cols


def test_all_columns_are_text(con):
    types = {r[1] for r in con.execute("describe raw_sales").fetchall()}
    assert types == {"VARCHAR"}
