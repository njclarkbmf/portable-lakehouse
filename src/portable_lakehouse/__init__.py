"""Portable medallion-architecture lakehouse built on DuckDB, DuckLake, dbt, and Dagster."""

from portable_lakehouse.config import LakehouseConfig, load_config
from portable_lakehouse.ducklake import (
    DuckLakeConfigError,
    attach_ducklake,
    configure_object_store,
    connect,
)

__version__ = "0.1.0"

__all__ = [
    "DuckLakeConfigError",
    "LakehouseConfig",
    "__version__",
    "attach_ducklake",
    "configure_object_store",
    "connect",
    "load_config",
]
