from pathlib import Path

import duckdb
import pytest

import run_pipeline

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "warehouse.duckdb"


@pytest.fixture(scope="session")
def con():
    """Build the warehouse once per test session, then hand out a read connection."""
    run_pipeline.run(DB)
    c = duckdb.connect(str(DB), read_only=True)
    yield c
    c.close()


def scalar(con, sql: str):
    return con.execute(sql).fetchone()[0]
