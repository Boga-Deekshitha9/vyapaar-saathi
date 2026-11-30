"""Verification script for the Vyapaar Saathi PostgreSQL database layer."""
from __future__ import annotations

import os
import sys

from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import app.models  # noqa: E402, F401
from app.database.connection import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

EXPECTED_TABLES = {
    "users",
    "businesses",
    "business_members",
    "products",
    "stock_movements",
    "customers",
    "sales",
    "sale_items",
    "expenses",
    "payments",
    "voice_requests",
}


def main() -> None:
    metadata_tables = set(Base.metadata.tables.keys())
    missing_meta = EXPECTED_TABLES - metadata_tables
    assert not missing_meta, f"Missing models in Base.metadata: {missing_meta}"
    print(f"[PASS] All 11 ORM models registered in Base.metadata: {sorted(metadata_tables)}")

    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar_one()
        assert result == 1
    print("[PASS] PostgreSQL connection succeeded (SELECT 1 == 1)")

    inspector = inspect(engine)
    db_tables = set(inspector.get_table_names())
    missing_db = EXPECTED_TABLES - db_tables
    assert not missing_db, f"Missing tables in PostgreSQL (run alembic upgrade head): {missing_db}"
    print(f"[PASS] All 11 tables exist in PostgreSQL: {sorted(EXPECTED_TABLES)}")

    client = TestClient(app)
    for path in ("/", "/health", "/db-health"):
        resp = client.get(path)
        assert resp.status_code == 200, f"{path} returned {resp.status_code}: {resp.text}"
        print(f"[PASS] GET {path} -> {resp.status_code} {resp.json()}")


if __name__ == "__main__":
    main()
