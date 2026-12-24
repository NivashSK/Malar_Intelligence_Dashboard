"""Run initial/refresh read-only sync from MEDAUDDBRPOS7 into MALAR_SILKS_APP reporting mart."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.db.app_db import SessionLocal
from app.db.sync_mart import run_full_sync


def main() -> None:
    print("Starting strictly read-only sync from MEDAUDDBRPOS7 -> MALAR_SILKS_APP reporting mart...")
    with SessionLocal() as db:
        res = run_full_sync(db, source_name="active")
        print(f"Status: {res.status}")
        print(f"Rows processed: {res.rows_processed:,}")
        print(f"Data window: {res.source_min_date} to {res.source_max_date}")
        print(f"Duration: {res.duration_seconds:.2f}s")
        print(f"Message: {res.message}")


if __name__ == "__main__":
    main()
