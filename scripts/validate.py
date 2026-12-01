"""Independent validation of the SQL pipeline.

`recount_raw` re-reads the raw MOJ sales CSVs with pandas only (no DuckDB,
no shared code with sql/), applies the minimum parsing needed to count deals
and sum prices per year x region, and `compare` lines that up against the
clean Parquet output. If a cleaning step silently drops, duplicates or
mis-dates rows, the two sides disagree.

Compared quantity is the published price (price_sar) on every row, including
outliers: the bulk-repeat value adjustment is a deliberate modelling choice,
validated separately in tests/test_quality.py.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

_STANDARD = {
    "الرقم المرجعي للصفقة": "ref",
    "المنطقة": "region",
    "تاريخ الصفقة ميلادي": "date",
    "السعر": "price",
}
_Q1_2023 = {
    "رقم مرجعي": "ref",
    "المنطقة": "region",
    "التاريخ": "date",
    "السعر بالريال السعودي": "price",
}


def _read(path: Path, columns: dict[str, str], date_format: str) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    df = df[list(columns)].rename(columns=columns)
    df = df.apply(lambda s: s.str.strip())
    df["date"] = pd.to_datetime(df["date"], format=date_format, errors="coerce")
    df["price"] = pd.to_numeric(df["price"].str.replace(",", "", regex=False), errors="coerce")
    df["ref"] = pd.to_numeric(df["ref"], errors="coerce")
    return df


_LETTERS = str.maketrans({"ة": "ه", "ى": "ي", "أ": "ا", "إ": "ا", "آ": "ا", "ـ": None})


def _region_key(name: str) -> str:
    key = " ".join(str(name).translate(_LETTERS).split())
    for prefix in ("المنطقه ", "منطقه "):
        if key.startswith(prefix):
            key = key[len(prefix):]
    return key


def map_regions(regions: pd.Series) -> pd.Series:
    """Map raw region spellings to the 13 English region names.

    Raises ValueError naming any spelling that can't be mapped, instead of
    silently dropping those rows (which would hide them from validation).
    """
    mapping = pd.read_csv(ROOT / "data" / "reference" / "region_mapping.csv", dtype=str)
    lookup = {}
    for variant, canonical_ar, canonical_en in mapping[["variant", "canonical_ar", "canonical_en"]].itertuples(index=False):
        lookup[_region_key(variant)] = canonical_en
        lookup[_region_key(canonical_ar)] = canonical_en
    keys = regions.map(_region_key)
    unknown = sorted(set(regions[~keys.isin(lookup)]))
    if unknown:
        raise ValueError(f"Unmapped region spellings: {unknown}")
    return keys.map(lookup)


def recount_raw(raw_dir: Path) -> pd.DataFrame:
    """Deals and summed price per (year, region_en), straight from the raw CSVs."""
    frames = []
    for path in sorted((raw_dir / "moj" / "sales").glob("MOJ-Sales-*.csv*")):
        if "2023-Q1" in path.name:
            frames.append(_read(path, _Q1_2023, "%m/%d/%Y"))
        else:
            frames.append(_read(path, _STANDARD, "%Y/%m/%d"))
    sales = pd.concat(frames, ignore_index=True)

    sales = sales.dropna(subset=["ref", "date", "price"])
    sales["region_en"] = map_regions(sales["region"])
    sales = sales.drop_duplicates(subset="ref")
    sales["year"] = sales["date"].dt.year
    return (sales.groupby(["year", "region_en"], as_index=False)
                 .agg(deals=("ref", "size"), value_sar=("price", "sum")))


def compare(recount: pd.DataFrame, clean_dir: Path) -> pd.DataFrame:
    """Join the raw recount to the clean Parquet totals; diffs in percent."""
    fact = pd.read_parquet(clean_dir / "fact_sales.parquet", columns=["date_key", "location_key", "price_sar"])
    loc = pd.read_parquet(clean_dir / "dim_location.parquet", columns=["location_key", "region_en"])
    fact = fact.merge(loc, on="location_key")
    fact["year"] = fact["date_key"] // 10000
    clean = (fact.groupby(["year", "region_en"], as_index=False)
                 .agg(deals_clean=("price_sar", "size"), value_clean=("price_sar", "sum")))

    out = recount.rename(columns={"deals": "deals_raw", "value_sar": "value_raw"}).merge(
        clean, on=["year", "region_en"], how="outer").fillna(0)
    out["deals_diff_pct"] = 100 * (out["deals_clean"] - out["deals_raw"]) / out["deals_raw"].where(out["deals_raw"] > 0, 1)
    out["value_diff_pct"] = 100 * (out["value_clean"] - out["value_raw"]) / out["value_raw"].where(out["value_raw"] > 0, 1)
    return out.sort_values(["year", "region_en"]).reset_index(drop=True)


if __name__ == "__main__":
    result = compare(recount_raw(ROOT / "data" / "raw"), ROOT / "data" / "clean")
    worst = result[["deals_diff_pct", "value_diff_pct"]].abs().max()
    print(result.to_string(index=False))
    print(f"\nLargest difference: deals {worst.deals_diff_pct:.4f}%, value {worst.value_diff_pct:.4f}%")
