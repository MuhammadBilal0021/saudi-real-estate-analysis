"""Run the SQL pipeline: every sql/NN_*.sql file, in name order, against one
DuckDB database file.

SQL files may use these placeholders (replaced with absolute POSIX paths):
    ${RAW}    data/raw          downloaded source files
    ${REF}    data/reference    hand-maintained lookup tables (committed)
    ${CLEAN}  data/clean        Parquet outputs

Usage:  python scripts/run_pipeline.py [--upto 03]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"
DB_PATH = ROOT / "data" / "warehouse.duckdb"
PLACEHOLDERS = {
    "${RAW}": (ROOT / "data" / "raw").as_posix(),
    "${REF}": (ROOT / "data" / "reference").as_posix(),
    "${CLEAN}": (ROOT / "data" / "clean").as_posix(),
}


def render(sql: str) -> str:
    for key, value in PLACEHOLDERS.items():
        sql = sql.replace(key, value)
    return sql


def run(db_path: Path = DB_PATH, upto: str | None = None, verbose: bool = False) -> None:
    """Execute sql/*.sql in order; stop after the file whose prefix equals `upto`."""
    (ROOT / "data" / "clean").mkdir(parents=True, exist_ok=True)
    # Cap memory so DuckDB spills to disk instead of failing on machines where
    # Power BI Desktop and a browser are also holding RAM.
    con = duckdb.connect(str(db_path), config={"memory_limit": "512MB", "threads": 2, "preserve_insertion_order": False})
    try:
        for path in sorted(SQL_DIR.glob("*.sql")):
            started = time.perf_counter()
            try:
                con.execute(render(path.read_text(encoding="utf-8")))
            except duckdb.Error as exc:
                raise RuntimeError(f"{path.name} failed: {exc}") from exc
            if verbose:
                print(f"{path.name:<28} {time.perf_counter() - started:6.1f}s")
            if upto and path.name.startswith(upto):
                break
    finally:
        con.close()


if __name__ == "__main__":
    upto = sys.argv[sys.argv.index("--upto") + 1] if "--upto" in sys.argv else None
    run(upto=upto, verbose=True)
