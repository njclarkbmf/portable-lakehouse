"""Bronze-layer Dagster ingestion assets writing into DuckLake."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import duckdb
from dagster import AssetExecutionContext, MaterializeResult, MetadataValue, asset
from dagster_duckdb import DuckDBResource

from portable_lakehouse.config import DEFAULT_CATALOG_ALIAS, load_config
from portable_lakehouse.ducklake import attach_ducklake, connect

logger = logging.getLogger(__name__)

# Inline customer records including an intentional older version for C002
# so Silver staging demonstrates deduplication by customer_id keeping latest.
INLINE_CUSTOMERS: list[dict[str, str]] = [
    {
        "customer_id": "C001",
        "customer_name": "Northwind Traders",
        "signup_date": "2024-01-15",
        "country": "US",
        "updated_at": "2025-01-10",
    },
    {
        "customer_id": "C002",
        "customer_name": "Blue Mesa Co",
        "signup_date": "2024-03-22",
        "country": "CA",
        "updated_at": "2024-06-01",
    },
    {
        "customer_id": "C002",
        "customer_name": "Blue Mesa Retail",
        "signup_date": "2024-03-22",
        "country": "CA",
        "updated_at": "2025-01-12",
    },
    {
        "customer_id": "C003",
        "customer_name": "Fjord Logistics",
        "signup_date": "2024-07-08",
        "country": "NO",
        "updated_at": "2025-01-14",
    },
]


def _sql_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def load_orders(
    con: duckdb.DuckDBPyConnection,
    csv_path: Path,
    *,
    alias: str = DEFAULT_CATALOG_ALIAS,
) -> int:
    """Idempotently load an orders CSV into ``<alias>.bronze.orders``."""
    resolved = csv_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(
            f"Orders CSV not found at {resolved}. "
            "Run `python scripts/seed_sample_data.py` or check your working directory."
        )

    con.execute(f"CREATE SCHEMA IF NOT EXISTS {alias}.bronze;")
    con.execute(
        f"CREATE OR REPLACE TABLE {alias}.bronze.orders AS "
        f"SELECT * FROM read_csv_auto({_sql_quote(str(resolved))}, header=true);"
    )
    row = con.execute(f"SELECT COUNT(*) FROM {alias}.bronze.orders;").fetchone()
    row_count = int(row[0]) if row else 0
    logger.info("Loaded %d rows into %s.bronze.orders from %s.", row_count, alias, resolved)
    return row_count


def _build_customers_dataframe(records: list[dict[str, str]]) -> Any:
    """Return a pandas DataFrame when available, or None if pandas is absent."""
    try:
        import pandas as pd

        return pd.DataFrame(records)
    except ImportError:
        logger.debug("pandas not installed; falling back to parameterized SQL VALUES.")
        return None


def load_customers(
    con: duckdb.DuckDBPyConnection,
    *,
    records: list[dict[str, str]] | None = None,
    alias: str = DEFAULT_CATALOG_ALIAS,
) -> int:
    """Idempotently load inline customer records into ``<alias>.bronze.customers``."""
    rows = records if records is not None else INLINE_CUSTOMERS
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {alias}.bronze;")

    df = _build_customers_dataframe(rows)
    if df is not None:
        con.register("_inline_customers_df", df)
        try:
            con.execute(
                f"CREATE OR REPLACE TABLE {alias}.bronze.customers AS "
                "SELECT * FROM _inline_customers_df;"
            )
        finally:
            con.unregister("_inline_customers_df")
    else:
        values_sql = ", ".join(
            "("
            f"{_sql_quote(r['customer_id'])}, "
            f"{_sql_quote(r['customer_name'])}, "
            f"{_sql_quote(r['signup_date'])}, "
            f"{_sql_quote(r['country'])}, "
            f"{_sql_quote(r['updated_at'])}"
            ")"
            for r in rows
        )
        con.execute(
            f"CREATE OR REPLACE TABLE {alias}.bronze.customers AS "
            "SELECT * FROM (VALUES "
            f"{values_sql}"
            ") AS t(customer_id, customer_name, signup_date, country, updated_at);"
        )

    row = con.execute(f"SELECT COUNT(*) FROM {alias}.bronze.customers;").fetchone()
    row_count = int(row[0]) if row else 0
    logger.info("Loaded %d rows into %s.bronze.customers.", row_count, alias)
    return row_count


@asset(group_name="bronze", compute_kind="duckdb")
def bronze_orders(
    context: AssetExecutionContext,
    duckdb: DuckDBResource,
) -> MaterializeResult[Any]:
    """Load ``data/sample_orders.csv`` into ``lake.bronze.orders``."""
    config = load_config()
    with duckdb.get_connection() as con:
        attach_ducklake(
            con,
            attach=config.ducklake_attach,
            data_path=config.ducklake_data_path,
            alias=config.catalog_alias,
        )
        row_count = load_orders(
            con,
            config.sample_orders_path,
            alias=config.catalog_alias,
        )

    context.log.info("Materialized %s.bronze.orders (%d rows).", config.catalog_alias, row_count)
    return MaterializeResult(
        metadata={
            "row_count": MetadataValue.int(row_count),
            "table": MetadataValue.text(f"{config.catalog_alias}.bronze.orders"),
            "source_path": MetadataValue.path(str(config.sample_orders_path)),
        }
    )


@asset(group_name="bronze", compute_kind="duckdb")
def bronze_customers(
    context: AssetExecutionContext,
    duckdb: DuckDBResource,
) -> MaterializeResult[Any]:
    """Load inline customer records into ``lake.bronze.customers``."""
    config = load_config()
    with duckdb.get_connection() as con:
        attach_ducklake(
            con,
            attach=config.ducklake_attach,
            data_path=config.ducklake_data_path,
            alias=config.catalog_alias,
        )
        row_count = load_customers(con, alias=config.catalog_alias)

    context.log.info("Materialized %s.bronze.customers (%d rows).", config.catalog_alias, row_count)
    return MaterializeResult(
        metadata={
            "row_count": MetadataValue.int(row_count),
            "table": MetadataValue.text(f"{config.catalog_alias}.bronze.customers"),
            "source": MetadataValue.text("inline_dataframe"),
        }
    )


def run_bronze_ingestion(
    orders_csv: Path | None = None,
    *,
    attach: str | None = None,
    data_path: str | None = None,
) -> dict[str, int]:
    """Execute both Bronze loads directly without starting a Dagster server."""
    config = load_config()
    target_csv = orders_csv or config.sample_orders_path

    con = connect(
        attach=attach or config.ducklake_attach,
        data_path=data_path or config.ducklake_data_path,
        alias=config.catalog_alias,
    )
    try:
        orders_count = load_orders(con, target_csv, alias=config.catalog_alias)
        customers_count = load_customers(con, alias=config.catalog_alias)
    finally:
        con.close()

    return {
        "bronze_orders": orders_count,
        "bronze_customers": customers_count,
    }
