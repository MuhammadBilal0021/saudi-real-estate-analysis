from pathlib import Path

import download_data as dd


def test_source_files_cover_all_sales_quarters():
    files = set(dd.SOURCE_FILES)
    for y in range(2020, 2027):
        for q in range(1, 5):
            if (y, q) > (2026, 1):
                continue
            stem = f"moj/sales/MOJ-Sales-{y}-Q{q}.csv"
            assert stem in files or stem + ".gz" in files, stem
    sales = [f for f in files if f.startswith("moj/sales/MOJ-Sales-")]
    assert len(sales) == 25
    assert "data/region_mapping.csv" in files
    assert "sama/SAMA-Table-12e.csv" in files
    assert "sama/SAMA-Table-12f.csv" in files
    assert len([f for f in files if f.startswith("kapsarc/KAPSARC-RE-")]) == 4
    assert len([f for f in files if f.startswith("rega/Rental-indicators-")]) == 13


def test_download_is_idempotent(tmp_path, monkeypatch):
    calls = []

    def fake_fetch(url: str, dest: Path) -> None:
        calls.append(url)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"x")

    monkeypatch.setattr(dd, "_fetch", fake_fetch)
    monkeypatch.setattr(dd, "REFERENCE_DIR", tmp_path / "ref")
    dd.download_all(tmp_path / "raw")
    first = len(calls)
    assert first == len(dd.SOURCE_FILES)
    dd.download_all(tmp_path / "raw")
    assert len(calls) == first
    dd.download_all(tmp_path / "raw", force=True)
    assert len(calls) == 2 * first
