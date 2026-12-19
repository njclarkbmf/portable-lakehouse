"""Environment-driven configuration for portable-lakehouse."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_DUCKLAKE_ATTACH = "ducklake:metadata.ducklake"
DEFAULT_DUCKLAKE_DATA_PATH = "data/lake/"
DEFAULT_CATALOG_ALIAS = "lake"
DEFAULT_DAGSTER_DUCKDB_DATABASE = ":memory:"
DEFAULT_DBT_TARGET = "dev"


def resolve_repo_root() -> Path:
    """Locate the repository root relative to this package or the current directory."""
    package_root = Path(__file__).resolve().parents[2]
    if (package_root / "dbt_project" / "dbt_project.yml").is_file():
        return package_root
    return Path.cwd().resolve()


@dataclass(frozen=True)
class LakehouseConfig:
    """Resolved deployment settings for the three lakehouse planes."""

    ducklake_attach: str
    ducklake_data_path: str
    catalog_alias: str
    dagster_duckdb_database: str
    dbt_project_dir: Path
    dbt_target: str
    sample_orders_path: Path
    maintenance_sql_path: Path
    log_level: str

    @property
    def is_postgres_catalog(self) -> bool:
        """Return True when the catalog URI targets PostgreSQL."""
        return self.ducklake_attach.startswith("ducklake:postgres:")

    @property
    def is_object_store_data_path(self) -> bool:
        """Return True when the Parquet data path targets remote object storage."""
        prefixes = ("s3://", "s3a://", "gs://", "gcs://", "az://", "abfss://")
        return self.ducklake_data_path.startswith(prefixes)

    @property
    def ducklake_catalog_path(self) -> Path | None:
        """Return the local catalog file path when using a file-backed DuckLake."""
        if self.is_postgres_catalog:
            return None
        prefix = "ducklake:"
        raw_path = (
            self.ducklake_attach[len(prefix) :]
            if self.ducklake_attach.startswith(prefix)
            else self.ducklake_attach
        )
        if not raw_path or raw_path == ":memory:":
            return None
        return Path(raw_path)

    def to_dbt_env(self) -> dict[str, str]:
        """Build environment variables consumed by ``dbt_project/profiles.yml``."""
        env = os.environ.copy()
        env["DUCKLAKE_ATTACH"] = self.ducklake_attach
        env["DUCKLAKE_METADATA"] = self.ducklake_attach
        env["DUCKLAKE_DATA_PATH"] = self.ducklake_data_path
        env["DBT_TARGET"] = self.dbt_target
        return env


def load_config(*, load_env_file: bool = True) -> LakehouseConfig:
    """Load configuration from environment variables and an optional ``.env`` file."""
    if load_env_file:
        load_dotenv(override=False)

    repo_root = resolve_repo_root()
    attach = (
        os.getenv("DUCKLAKE_ATTACH")
        or os.getenv("DUCKLAKE_METADATA")
        or DEFAULT_DUCKLAKE_ATTACH
    )
    data_path = os.getenv("DUCKLAKE_DATA_PATH") or DEFAULT_DUCKLAKE_DATA_PATH
    dagster_db = os.getenv("DAGSTER_DUCKDB_DATABASE") or DEFAULT_DAGSTER_DUCKDB_DATABASE
    dbt_target = os.getenv("DBT_TARGET") or DEFAULT_DBT_TARGET
    log_level = os.getenv("PORTABLE_LAKEHOUSE_LOG_LEVEL") or "INFO"

    return LakehouseConfig(
        ducklake_attach=attach,
        ducklake_data_path=data_path,
        catalog_alias=DEFAULT_CATALOG_ALIAS,
        dagster_duckdb_database=dagster_db,
        dbt_project_dir=repo_root / "dbt_project",
        dbt_target=dbt_target,
        sample_orders_path=repo_root / "data" / "sample_orders.csv",
        maintenance_sql_path=repo_root / "scripts" / "maintenance.sql",
        log_level=log_level.upper(),
    )
