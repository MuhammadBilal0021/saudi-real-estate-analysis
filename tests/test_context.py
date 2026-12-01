import datetime as dt

from conftest import scalar


def test_sama_has_quarters_2016_onward(con):
    # 12f (new mortgages) starts 2016 Q1; 12e (loan stock) starts 2009 Q1. No gaps up to 2025 Q4.
    for table, first in (("12e", dt.date(2009, 1, 1)), ("12f", dt.date(2016, 1, 1))):
        qs = [r[0] for r in con.execute(
            "select distinct quarter_start from fact_mortgages_q where source_table = ? order by 1", [table]).fetchall()]
        assert qs[0] == first, (table, qs[0])
        assert qs[-1] >= dt.date(2025, 10, 1), (table, qs[-1])
        expected = (qs[-1].year - first.year) * 4 + (qs[-1].month - 1) // 3 + 1
        assert len(qs) == expected, (table, len(qs), expected)


def test_sama_values(con):
    v = scalar(con, """select value from fact_mortgages_q where source_table='12e' and segment='Total'
                       and measure='loans_outstanding_sar_mn' and quarter_start='2025-10-01'""")
    assert round(v, 1) == 951302.4
    n = scalar(con, """select value from fact_mortgages_q where source_table='12f' and segment='Total'
                       and measure='new_contracts' and quarter_start='2016-01-01'""")
    assert n == 6605


def test_kapsarc_general_index_kingdom(con):
    avg2014 = scalar(con, """select avg(index_value) from fact_price_index_q
                             where base_year = 2014 and region_en = 'Kingdom' and item = 'General index'
                               and year(quarter_start) = 2014""")
    assert abs(avg2014 - 100) <= 1


def test_kapsarc_regions_all_13(con):
    n = scalar(con, "select count(distinct region_en) from fact_price_index_q where base_year = 2023 and region_en <> 'Kingdom'")
    assert n == 13


def test_rent_regions_all_13(con):
    assert scalar(con, "select count(distinct region_en) from fact_rent") == 13
    assert scalar(con, "select count(*) from fact_rent where region_en is null or quarter_start is null") == 0


def test_rent_rows_all_loaded(con):
    assert scalar(con, "select count(*) from fact_rent") == 19954
