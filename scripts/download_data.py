"""Download the source files this project needs from the Saudi Real Estate
Open Data mirror (github.com/civillizard/Saudi-Real-Estate-Data).

Only the files used by the pipeline are fetched (~170 MB), not the full
~910 MB repository. Existing files are skipped unless --force is given.

Usage:  python scripts/download_data.py [--force]
"""
from __future__ import annotations

import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/civillizard/Saudi-Real-Estate-Data/main/"
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
REFERENCE_DIR = ROOT / "data" / "reference"

# Two quarters are stored gzipped in the source repository.
_GZ_QUARTERS = {(2020, 4), (2021, 1)}

_SALES = [
    f"moj/sales/MOJ-Sales-{y}-Q{q}.csv" + (".gz" if (y, q) in _GZ_QUARTERS else "")
    for y in range(2020, 2027)
    for q in range(1, 5)
    if (y, q) <= (2026, 1)
]

_RENTAL_REGIONS = [
    "Cities-in-Riyadh-region", "cities-Asir-region", "cities-in-Al-Baha-region",
    "cities-in-Al-jawf-region", "cities-in-Eastern-Province", "cities-in-Hail-region",
    "cities-in-Jazan-region", "cities-in-Madinah-region", "cities-in-Makkah-region",
    "cities-in-N-B-region", "cities-in-Najran-region", "cities-in-Qassim-region",
    "cities-in-Tabuk-region",
]

SOURCE_FILES: list[str] = [
    *_SALES,
    "data/region_mapping.csv",
    "sama/SAMA-Table-12e.csv",
    "sama/SAMA-Table-12f.csv",
    "kapsarc/KAPSARC-RE-Price-Index-2014base.csv",
    "kapsarc/KAPSARC-RE-Price-Index-2023base.csv",
    "kapsarc/KAPSARC-RE-Index-Regions-2014base.csv",
    "kapsarc/KAPSARC-RE-Index-Regions-2023base.csv",
    *[f"rega/Rental-indicators-for-{r}.csv" for r in _RENTAL_REGIONS],
]


def _fetch(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "saudi-re-analysis/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
        shutil.copyfileobj(resp, out)
    tmp.replace(dest)


def download_all(dest: Path = RAW_DIR, force: bool = False) -> list[Path]:
    """Download every file in SOURCE_FILES into dest/<same relative path>."""
    paths = []
    for rel in SOURCE_FILES:
        target = dest / rel
        if force or not target.exists():
            _fetch(BASE_URL + urllib.parse.quote(rel), target)
        paths.append(target)
    REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
    ref = REFERENCE_DIR / "region_mapping.csv"
    if force or not ref.exists():
        shutil.copyfile(dest / "data/region_mapping.csv", ref)
    return paths


if __name__ == "__main__":
    got = download_all(force="--force" in sys.argv)
    total = sum(p.stat().st_size for p in got)
    print(f"{len(got)} files, {total / 1e6:.0f} MB in {RAW_DIR}")
