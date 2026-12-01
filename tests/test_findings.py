"""The README's headline numbers must match the warehouse."""
from pathlib import Path

from conftest import scalar

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")


def test_duplicate_count_matches_quality_summary(con):
    n = int(scalar(con, "select value from quality_summary where check_name = 'duplicate_refs_removed'"))
    assert f"{n:,} transactions appeared twice" in README, n


def test_f4_residential_medians(con):
    med = dict(con.execute("""select date_key // 10000, median(price_per_m2) from fact_sales
                              where not is_outlier and classification_key = 1
                                and date_key // 10000 in (2020, 2021, 2025) group by 1""").fetchall())
    assert round(med[2021]) == 450 and round(med[2025]) == 1000 and round(med[2020]) == 340
    assert "450 → 1,000 SAR" in README


def test_f1_and_f7_shares(con):
    riyadh = scalar(con, """select sum(value_sar) filter (l.city_en = 'Riyadh') / sum(value_sar)
                            from fact_sales f join dim_location l using (location_key)""")
    assert round(riyadh * 100, 1) == 43.6 and "Riyadh city is 43.6%" in README
    share = dict(con.execute("""select date_key // 10000, avg((price_sar >= 1000000)::int) from fact_sales
                                where date_key // 10000 in (2020, 2025) group by 1""").fetchall())
    assert round(share[2020] * 100, 1) == 11.7 and round(share[2025] * 100, 1) == 21.0
