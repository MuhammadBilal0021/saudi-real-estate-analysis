from conftest import scalar


def test_low_price_and_tiny_area_flagged(con):
    assert scalar(con, "select count(*) from sales_flagged where price_sar <= 1000 and outlier_reason is distinct from 'low_price'") == 0
    assert scalar(con, "select count(*) from sales_flagged where area_m2 <= 10 and price_sar > 1000 and outlier_reason not in ('tiny_area','bulk_repeat')") == 0


def test_bulk_repeat_counted_once(con):
    # One 31.8bn SAR Riyadh deal was published on two parcel rows.
    rows = con.execute("select value_sar, outlier_reason from sales_flagged where transaction_ref in (9668721, 9675186) order by transaction_ref").fetchall()
    assert sum(r[0] for r in rows) == 31_837_504_626
    assert 'bulk_repeat' in [r[1] for r in rows]
    assert scalar(con, "select count(*) from sales_flagged where outlier_reason = 'bulk_repeat' and (value_sar <> 0 or price_per_m2 is not null)") == 0


def test_identical_small_prices_not_bulk(con):
    assert scalar(con, "select count(*) from sales_flagged where outlier_reason = 'bulk_repeat' and price_sar < 10000000") == 0


def test_iqr_rule(con):
    grp = con.execute("""
        select city_key, classification_en, year(deal_date) y
        from sales_flagged where price_per_m2 is not null and outlier_reason is distinct from 'bulk_repeat'
          and outlier_reason is distinct from 'tiny_area'
        group by all having count(*) between 200 and 2000 order by 1, 2, 3 limit 1""").fetchone()
    vals = con.execute("""
        select price_per_m2, outlier_reason = 'iqr' from sales_flagged
        where city_key = ? and classification_en = ? and year(deal_date) = ? and price_per_m2 is not null
          and outlier_reason is distinct from 'bulk_repeat' and outlier_reason is distinct from 'tiny_area'
          and price_sar > 1000""", list(grp)).fetchall()
    xs = sorted(v for v, _ in vals)
    q1, q3 = con.execute("select quantile_cont(x, 0.25), quantile_cont(x, 0.75) from unnest(?) t(x)", [xs]).fetchone()
    lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    for v, flagged in vals:
        assert bool(flagged) == (v < lo or v > hi), (v, lo, hi)


def test_outlier_pct_reasonable(con):
    pct = scalar(con, "select avg(is_outlier::int) * 100 from sales_flagged")
    assert 0.5 <= pct <= 15, pct


def test_value_sar_never_null(con):
    assert scalar(con, "select count(*) from sales_flagged where value_sar is null") == 0


def test_quality_summary_complete(con):
    names = {r[0] for r in con.execute("select check_name from quality_summary").fetchall()}
    assert {"raw_rows", "clean_rows", "rejected_rows", "duplicate_refs_removed",
            "outlier_rows", "outlier_pct", "bulk_repeat_rows", "bulk_repeat_value_removed_sar"} <= names
