import datetime as dt

from conftest import scalar


def row(con, ref: int):
    return con.execute("select * from clean_sales where transaction_ref = ?", [ref]).fetchone()


def col(con, ref: int, name: str):
    return con.execute(f"select {name} from clean_sales where transaction_ref = ?", [ref]).fetchone()[0]


def test_comma_number_parsed(con):
    assert col(con, 32126569, "price_sar") == 116_187_500
    assert col(con, 32126569, "area_m2") == 17_875.0


def test_2023q1_parsed(con):
    assert col(con, 18923186, "deal_date") == dt.date(2023, 1, 1)
    assert col(con, 18923186, "price_sar") == 32_000
    assert col(con, 18923186, "area_m2") == 630.0
    assert col(con, 18923186, "property_type_ar") == "قطعة أرض"
    assert col(con, 18923186, "region_en") == "Riyadh"


def test_decimal_price_format_2023q2(con):
    # 2023 Q2-Q3 publish prices as "50000.0" instead of "50,000"
    n = scalar(con, "select count(*) from clean_sales where source_file in ('MOJ-Sales-2023-Q2','MOJ-Sales-2023-Q3') and price_sar is null")
    assert n == 0


def test_every_row_maps_to_13_regions(con):
    assert scalar(con, "select count(*) from clean_sales where region_en is null") == 0
    assert scalar(con, "select count(distinct region_en) from clean_sales") == 13


def test_date_range(con):
    assert scalar(con, "select count(*) from clean_sales where deal_date is null") == 0
    assert scalar(con, "select min(deal_date) from clean_sales") >= dt.date(2020, 1, 1)
    assert scalar(con, "select max(deal_date) from clean_sales") <= dt.date(2026, 3, 31)


def test_no_duplicate_refs(con):
    assert scalar(con, "select count(*) - count(distinct transaction_ref) from clean_sales") == 0


def test_2025q2_file_duplicates_removed(con):
    # The published 2025-Q2 file repeats 2024-Q2: those deals must count once, dated 2024.
    assert scalar(con, "select count(*) from clean_sales where deal_date between '2025-04-01' and '2025-06-30'") == 0
    assert scalar(con, "select count(*) from clean_sales where transaction_ref = 24237981") == 1


def test_district_split(con):
    assert col(con, 32126569, "district_ar") == "Other"          # 'عرقه/أخرى'
    assert col(con, 18923186, "district_ar") == "Other"          # 2023 Q1 'حي/أخرى'
    assert col(con, 18920819, "district_ar") == "الريان"          # 2023 Q1 'حي/الريان'
    assert scalar(con, "select count(*) from clean_sales where district_ar is null or district_ar = ''") == 0


def test_city_spelling_variants_merged(con):
    # 'جده' and 'جدة' must be one city
    assert scalar(con, "select count(distinct city_ar) from clean_sales where city_key = (select city_key from clean_sales where city_ar like 'جد%' limit 1)") == 1


def test_classification_english(con):
    got = {r[0] for r in con.execute("select distinct classification_en from clean_sales").fetchall()}
    assert {"Residential", "Commercial", "Agricultural", "Industrial"} <= got
    assert got <= {"Residential", "Commercial", "Agricultural", "Industrial", "Other", "Mixed"}


def test_row_loss_under_half_percent(con):
    raw = scalar(con, "select count(distinct transaction_ref_raw) from (select \"الرقم المرجعي للصفقة\" transaction_ref_raw from raw_sales union all select \"رقم مرجعي\" from raw_sales_2023q1)")
    clean = scalar(con, "select count(*) from clean_sales")
    rejects = scalar(con, "select count(*) from clean_sales_rejects")
    assert clean >= 0.995 * raw
    assert clean + rejects >= raw - 1   # every raw ref is either clean or rejected (NULL ref counted once)


def test_city_of_prefix_merged(con):
    # 'مدينة المدينة المنورة' (1,380 rows) is the same city as 'المدينة المنورة'
    assert scalar(con, "select count(*) from clean_sales where city_ar like 'مدينة %'") == 0


def test_no_rows_rejected_for_unknown_region(con):
    assert scalar(con, "select count(*) from clean_sales_rejects where reject_reason = 'unknown_region'") == 0


def test_region_lookup_tolerates_unseen_spellings(con):
    # Spellings not in region_mapping.csv must still resolve via the normalised key.
    for spelling, expected in [("منطقه الرياض", "Riyadh"), ("الشرقيه", "Eastern Province"),
                               ("المنطقة الشرقيه", "Eastern Province"), ("منطقة المدينه المنوره", "Madinah")]:
        got = con.execute("select region_en from region_keys where region_key = region_key(?)", [spelling]).fetchall()
        assert got == [(expected,)], (spelling, got)
