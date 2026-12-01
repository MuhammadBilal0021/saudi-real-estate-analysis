import datetime as dt

from conftest import scalar


def test_fact_rows_equal_flagged_rows(con):
    assert scalar(con, "select count(*) from fact_sales") == scalar(con, "select count(*) from sales_flagged")


def test_every_fact_key_resolves(con):
    assert scalar(con, "select count(*) from fact_sales f anti join dim_date d using (date_key)") == 0
    assert scalar(con, "select count(*) from fact_sales f anti join dim_location d using (location_key)") == 0
    assert scalar(con, "select count(*) from fact_sales f anti join dim_classification d using (classification_key)") == 0


def test_every_city_has_english_name(con):
    assert scalar(con, "select count(*) from dim_location where city_en is null or city_en = ''") == 0


def test_value_reconciles(con):
    assert scalar(con, "select sum(value_sar::decimal(18,2)) from fact_sales") == scalar(con, "select sum(value_sar::decimal(18,2)) from sales_flagged")


def test_dim_date_span_and_labels(con):
    assert scalar(con, "select min(date) from dim_date") == dt.date(2009, 1, 1)   # SAMA loan stock starts 2009
    assert scalar(con, "select max(date) from dim_date") == dt.date(2026, 12, 31)
    assert scalar(con, "select quarter_label from dim_date where date = '2024-05-10'") == "Q2 2024"
    assert scalar(con, "select quarter_start from dim_date where date = '2024-05-10'") == dt.date(2024, 4, 1)
    assert scalar(con, "select date_key from dim_date where date = '2024-05-10'") == 20240510


def test_dim_date_flags_missing_quarter(con):
    assert scalar(con, "select bool_and(not has_sales_data) from dim_date where quarter_label = 'Q2 2025'")
    assert scalar(con, "select bool_and(has_sales_data) from dim_date where quarter_label = 'Q1 2025'")


def test_dim_location_unique(con):
    assert scalar(con, "select count(*) - count(distinct (region_en, city_key, district_ar)) from dim_location") == 0


def test_deal_size_bands(con):
    bands = {r[0] for r in con.execute("select distinct deal_size_band from fact_sales").fetchall()}
    assert bands == {"<500K", "500K-1M", "1M-2M", "2M-5M", "5M-20M", "20M+"}
    assert scalar(con, "select deal_size_band from fact_sales where transaction_ref = 18923186") == "<500K"
    assert scalar(con, "select deal_size_band_order from fact_sales where transaction_ref = 18923186") == 1


def test_comparable_yoy_flag(con):
    # 2025 Q2 has no data, so Q2 2025 and Q2 2026 can't be compared; Q2 2024 still compares with Q2 2023.
    flags = dict(con.execute("select quarter_label, bool_and(comparable_yoy) from dim_date group by 1").fetchall())
    assert flags["Q2 2025"] is False
    assert flags["Q2 2024"] is True
    assert flags["Q1 2025"] is True
    assert flags["Q1 2020"] is False     # no 2019 sales data
    assert flags["Q2 2026"] is False     # no 2026 Q2 data yet


def test_latest_quarter_is_provisional(con):
    # The most recent published quarter (2026 Q1, half the deals of 2025 Q1) may be
    # incomplete, so it must not be used for year-on-year comparisons.
    flags = dict(con.execute("select quarter_label, bool_and(comparable_yoy) from dim_date group by 1").fetchall())
    assert flags["Q1 2026"] is False
    assert scalar(con, "select bool_and(is_provisional) from dim_date where quarter_label = 'Q1 2026'")
    assert scalar(con, "select bool_or(is_provisional) from dim_date where year < 2026") is False
