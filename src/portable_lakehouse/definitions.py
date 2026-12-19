"""Dagster Definitions wiring Bronze ingestion assets and dbt medallion models."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from dagster import AssetExecutionContext, Definitions
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets
from dagster_duckdb import DuckDBResource

from portable_lakehouse.config import load_config
from portable_lakehouse.ingestion import bronze_customers, bronze_orders

config = load_config()

dbt_project = DbtProject(
    project_dir=config.dbt_project_dir,
    profiles_dir=config.dbt_project_dir,
    target=config.dbt_target,
)
dbt_project.prepare_if_dev()


@dbt_assets(manifest=dbt_project.manifest_path)
def lakehouse_dbt_assets(
    context: AssetExecutionContext,
    dbt: DbtCliResource,
) -> Iterator[Any]:
    """Execute ``dbt build`` for Silver and Gold medallion models and tests."""
    yield from dbt.cli(["build"], context=context).stream()


defs = Definitions(
    assets=[bronze_orders, bronze_customers, lakehouse_dbt_assets],
    resources={
        "duckdb": DuckDBResource(database=config.dagster_duckdb_database),
        "dbt": DbtCliResource(
            project_dir=dbt_project,
            profiles_dir=config.dbt_project_dir,
            target=config.dbt_target,
        ),
    },
)
