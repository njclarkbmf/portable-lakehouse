"""Tests for Bronze layer ingestion helpers and Dagster assets."""

from __future__ import annotations

from pathlib import Path

import pytest

from portable_lakehouse.ducklake import connect
from portable_lakehouse.ingestion import load_customers, load_orders, run_bronze_ingestion


def _write_temp_orders_csv(path: Path) -> Path:
    path.write_text(
        "order_id,customer_id,order_date,amount,status\n"
        "O1,C001,2025-01-10,100.00,completed\n"
        "O2,C002,2025-01-10,50.00,pending\n"
        "O3,C003,2025-01-11,25.50,cancelled\n",
        encoding="utf-8",
    )
    return path


def test_bronze_orders_loads_schema_and_is_idempotent(tmp_path: Path) -> None:
    """load_orders creates lake.bronze.orders with expected columns and row count."""
    csv_path = _write_temp_orders_csv(tmp_path / "orders.csv")
    attach_uri = f"ducklake:{tmp_path / 'metadata.ducklake'}"
    data_dir = str(tmp_path / "lake")

    con = connect(attach=attach_uri, data_path=data_dir)
    try:
        first_count = load_orders(con, csv_path)
        second_count = load_orders(con, csv_path)
        assert first_count == 3
        assert second_count == 3

        cols = [
            row[0]
            for row in con.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_catalog = 'lake' "
                "AND table_schema = 'bronze' "
                "AND table_name = 'orders' "
                "ORDER BY ordinal_position;"
            ).fetchall()
        ]
        assert cols == ["order_id", "customer_id", "order_date", "amount", "status"]
    finally:
        con.close()


def test_bronze_customers_loads_inline_records(tmp_path: Path) -> None:
    """load_customers loads inline records including duplicate C002 rows for staging dedupe."""
    attach_uri = f"ducklake:{tmp_path / 'metadata.ducklake'}"
    data_dir = str(tmp_path / "lake")

    con = connect(attach=attach_uri, data_path=data_dir)
    try:
        count = load_customers(con)
        assert count == 4
        distinct_customers = con.execute(
            "SELECT COUNT(DISTINCT customer_id) FROM lake.bronze.customers;"
        ).fetchone()
        assert distinct_customers == (3,)
    finally:
        con.close()


def test_run_bronze_ingestion_missing_csv_raises(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """run_bronze_ingestion raises FileNotFoundError for a missing CSV path."""
    monkeypatch.setenv("DUCKLAKE_ATTACH", f"ducklake:{tmp_path / 'metadata.ducklake'}")
    monkeypatch.setenv("DUCKLAKE_DATA_PATH", str(tmp_path / "lake"))
    with pytest.raises(FileNotFoundError, match="Orders CSV not found"):
        run_bronze_ingestion(orders_csv=tmp_path / "does_not_exist.csv")
