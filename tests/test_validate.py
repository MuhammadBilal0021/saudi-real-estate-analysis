from pathlib import Path

import validate

ROOT = Path(__file__).resolve().parents[1]


def test_recount_matches_clean(con):  # `con` builds the warehouse + Parquet first
    recount = validate.recount_raw(ROOT / "data" / "raw")
    cmp = validate.compare(recount, ROOT / "data" / "clean")
    assert len(cmp) >= 13 * 6           # 13 regions x 2020-2026
    bad = cmp[(cmp.deals_diff_pct.abs() > 0.5) | (cmp.value_diff_pct.abs() > 0.5)]
    assert bad.empty, bad.to_string()


def test_recount_is_independent_of_duckdb():
    src = (ROOT / "scripts" / "validate.py").read_text(encoding="utf-8")
    recount_src = src.split("def recount_raw")[1].split("\ndef ")[0]
    assert "duckdb" not in recount_src


def test_recount_region_mapping_fails_loudly_on_unknown():
    import pandas as pd
    import pytest
    mapped = validate.map_regions(pd.Series(["منطقه الرياض", "الشرقيه"]))
    assert list(mapped) == ["Riyadh", "Eastern Province"]
    with pytest.raises(ValueError, match="Atlantis"):
        validate.map_regions(pd.Series(["منطقة الرياض", "Atlantis"]))
