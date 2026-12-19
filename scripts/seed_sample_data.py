#!/usr/bin/env python3
"""Regenerate deterministic sample CSV files under ``data/``."""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from portable_lakehouse.config import resolve_repo_root

logger = logging.getLogger(__name__)

SAMPLE_CUSTOMERS: list[tuple[str, str, str, str]] = [
    ("C001", "Northwind Traders", "2024-01-15", "US"),
    ("C002", "Blue Mesa Retail", "2024-03-22", "CA"),
    ("C003", "Fjord Logistics", "2024-07-08", "NO"),
]

SAMPLE_ORDERS: list[tuple[str, str, str, str, str]] = [
    ("O1001", "C001", "2025-01-10", "120.00", "completed"),
    ("O1002", "C002", "2025-01-10", "85.50", "completed"),
    ("O1003", "C003", "2025-01-10", "200.00", "pending"),
    ("O1004", "C001", "2025-01-10", "45.00", "cancelled"),
    ("O1005", "C002", "2025-01-10", "64.50", " completed"),
    ("O1006", "C003", "2025-01-11", "310.00", "completed"),
    ("O1007", "C001", "2025-01-11", "95.00", "Completed"),
    ("O1008", "C002", "2025-01-11", "150.00", "pending"),
    ("O1009", "C003", "2025-01-11", "75.00", "cancelled"),
    ("O1010", "C001", "2025-01-11", "220.00", "completed"),
    ("O1011", "C002", "2025-01-12", "180.00", "completed"),
    ("O1012", "C003", "2025-01-12", "60.00", "pending"),
    ("O1013", "C001", "2025-01-12", "410.00", "completed"),
    ("O1014", "C002", "2025-01-12", "55.00", "cancelled"),
    ("O1015", "C003", "2025-01-12", "130.00", "completed"),
    ("O1016", "C001", "2025-01-13", "250.00", "completed"),
    ("O1017", "C002", "2025-01-13", "90.00", "pending"),
    ("O1018", "C003", "2025-01-13", "175.00", "completed"),
    ("O1019", "C001", "2025-01-13", "40.00", " cancelled"),
    ("O1020", "C002", "2025-01-13", "300.00", "completed"),
    ("O1021", "C003", "2025-01-14", "145.00", "completed"),
    ("O1022", "C001", "2025-01-14", "215.00", "completed"),
    ("O1023", "C002", "2025-01-14", "110.00", "pending"),
    ("O1024", "C003", "2025-01-14", "80.00", "cancelled"),
]


def _write_csv(path: Path, header: list[str], rows: list[tuple[str, ...]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main() -> int:
    """Write ``data/sample_orders.csv`` and ``data/sample_customers.csv``."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    data_dir = resolve_repo_root() / "data"
    orders_path = data_dir / "sample_orders.csv"
    customers_path = data_dir / "sample_customers.csv"

    _write_csv(
        orders_path,
        ["order_id", "customer_id", "order_date", "amount", "status"],
        SAMPLE_ORDERS,
    )
    _write_csv(
        customers_path,
        ["customer_id", "customer_name", "signup_date", "country"],
        SAMPLE_CUSTOMERS,
    )
    logger.info("Seeded %d orders into %s.", len(SAMPLE_ORDERS), orders_path)
    logger.info("Seeded %d customers into %s.", len(SAMPLE_CUSTOMERS), customers_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
