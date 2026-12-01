import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "warehouse.duckdb"


@pytest.fixture(scope="session")
def con():
    """Build the warehouse once per test session, then hand out a read connection.

    The pipeline runs in its own process: DuckDB hits allocation failures on
    Windows when pandas/pyarrow are already loaded in the same process (as
    they are once pytest has imported the validation tests).
    """
    subprocess.run([sys.executable, str(ROOT / "scripts" / "run_pipeline.py")], check=True,
                   stdout=subprocess.DEVNULL)
    c = duckdb.connect(str(DB), read_only=True)
    yield c
    c.close()


def scalar(con, sql: str):
    return con.execute(sql).fetchone()[0]
