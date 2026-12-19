"""End-to-end dbt build test against a temporary DuckLake catalog."""

from __future__ import annotations

import os
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path

from portable_lakehouse.config import resolve_repo_root
from portable_lakehouse.ducklake import connect
from portable_lakehouse.ingestion import run_bronze_ingestion


def test_dbt_build_produces_expected_fct_orders(tmp_path: Path) -> None:
    """Running dbt build on sample data produces the expected Gold mart aggregates."""
    repo_root = resolve_repo_root()
    dbt_dir = repo_root / "dbt_project"
    sample_csv = repo_root / "data" / "sample_orders.csv"
    catalog_file = tmp_path / "metadata.ducklake"
    data_dir = tmp_path / "lake"
    attach_uri = f"ducklake:{catalog_file}"

    counts = run_bronze_ingestion(
        orders_csv=sample_csv,
        attach=attach_uri,
        data_path=str(data_dir),
    )
    assert counts == {"bronze_orders": 24, "bronze_customers": 4}

    env = os.environ.copy()
    env["DUCKLAKE_ATTACH"] = attach_uri
    env["DUCKLAKE_METADATA"] = attach_uri
    env["DUCKLAKE_DATA_PATH"] = str(data_dir)
    env["DBT_TARGET"] = "dev"

    result = subprocess.run(
        [
            "dbt",
            "build",
            "--project-dir",
            str(dbt_dir),
            "--profiles-dir",
            str(dbt_dir),
            "--target",
            "dev",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, (
        f"dbt build failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )

    con = connect(attach=attach_uri, data_path=str(data_dir))
    try:
        rows = con.execute(
            "SELECT order_date, order_count, revenue, avg_order_value "
            "FROM lake.gold.fct_orders "
            "ORDER BY order_date;"
        ).fetchall()
    finally:
        con.close()

    expected = [
        (date(2025, 1, 10), 5, Decimal("270.00"), Decimal("103.00")),
        (date(2025, 1, 11), 5, Decimal("625.00"), Decimal("170.00")),
        (date(2025, 1, 12), 5, Decimal("720.00"), Decimal("167.00")),
        (date(2025, 1, 13), 5, Decimal("725.00"), Decimal("171.00")),
        (date(2025, 1, 14), 4, Decimal("360.00"), Decimal("137.50")),
    ]
    assert rows == expected
