"""DuckLake connection, extension loading, and object-store secret helpers."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from urllib.parse import urlparse

import duckdb

from portable_lakehouse.config import (
    DEFAULT_CATALOG_ALIAS,
    DEFAULT_DUCKLAKE_ATTACH,
    DEFAULT_DUCKLAKE_DATA_PATH,
)

logger = logging.getLogger(__name__)

_OBJECT_STORE_PREFIXES = ("s3://", "s3a://", "gs://", "gcs://", "az://", "abfss://")


class DuckLakeConfigError(RuntimeError):
    """Raised when DuckLake cannot be configured or attached."""


def _sql_quote(value: str) -> str:
    """Escape a string literal for inclusion inside single-quoted DuckDB SQL."""
    return "'" + value.replace("'", "''") + "'"


def _validate_identifier(identifier: str) -> str:
    """Validate a simple SQL identifier such as a catalog alias or schema name."""
    if not identifier or not identifier.replace("_", "").isalnum() or identifier[0].isdigit():
        raise DuckLakeConfigError(
            f"Invalid SQL identifier: {identifier!r}. "
            "Use letters, digits, and underscores starting with a letter or underscore."
        )
    return identifier


def _is_object_store_path(data_path: str) -> bool:
    return data_path.startswith(_OBJECT_STORE_PREFIXES)


def _ensure_local_paths(attach: str, data_path: str, *, read_only: bool) -> None:
    """Create missing local parent directories when running against local disk."""
    if read_only:
        return

    if not _is_object_store_path(data_path):
        local_data_dir = Path(data_path)
        local_data_dir.mkdir(parents=True, exist_ok=True)

    if attach.startswith("ducklake:") and not attach.startswith("ducklake:postgres:"):
        raw_catalog = attach[len("ducklake:") :]
        if raw_catalog and raw_catalog != ":memory:":
            parent = Path(raw_catalog).parent
            if str(parent) not in ("", "."):
                parent.mkdir(parents=True, exist_ok=True)


def _load_extension(con: duckdb.DuckDBPyConnection, name: str) -> None:
    """Install and load a DuckDB extension, falling back to LOAD when cached offline."""
    try:
        con.execute(f"LOAD {name};")
        return
    except duckdb.Error:
        logger.debug("Extension %s not yet loaded locally; attempting INSTALL.", name)

    try:
        con.execute(f"INSTALL {name};")
        con.execute(f"LOAD {name};")
    except duckdb.Error as exc:
        raise DuckLakeConfigError(
            f"Failed to install or load DuckDB extension '{name}': {exc}\n"
            "Remediation: ensure internet access for the first run and execute "
            f"`python -c \"import duckdb; duckdb.execute('INSTALL {name}; LOAD {name};')\"`. "
            "For air-gapped environments, pre-populate ~/.duckdb/extensions/."
        ) from exc


def _normalize_endpoint(raw_endpoint: str) -> tuple[str, bool | None]:
    """Strip scheme from an S3 endpoint URL and infer whether SSL should be enabled."""
    if raw_endpoint.startswith(("http://", "https://")):
        parsed = urlparse(raw_endpoint)
        host_port = parsed.netloc or parsed.path
        return host_port, parsed.scheme == "https"
    return raw_endpoint, None


def configure_object_store(con: duckdb.DuckDBPyConnection) -> bool:
    """Configure an S3/MinIO DuckDB secret from environment variables.

    Reads ``AWS_ACCESS_KEY_ID``, ``AWS_SECRET_ACCESS_KEY``, ``AWS_ENDPOINT_URL``,
    ``AWS_REGION``, ``S3_URL_STYLE``, and optional ``S3_USE_SSL``.

    Returns True when a secret was created, or False when no AWS credentials
    are present in the environment.
    """
    key_id = os.getenv("AWS_ACCESS_KEY_ID")
    secret = os.getenv("AWS_SECRET_ACCESS_KEY")
    if not key_id and not secret:
        return False
    if not key_id or not secret:
        raise DuckLakeConfigError(
            "Incomplete object-store credentials: both AWS_ACCESS_KEY_ID and "
            "AWS_SECRET_ACCESS_KEY must be set.\n"
            "Remediation: export both variables (see .env.example) or unset both "
            "when using local disk storage."
        )

    _load_extension(con, "httpfs")

    region = os.getenv("AWS_REGION", "us-east-1")
    url_style = os.getenv("S3_URL_STYLE", "path").lower()
    raw_endpoint = os.getenv("AWS_ENDPOINT_URL", "").strip()
    explicit_ssl = os.getenv("S3_USE_SSL", "").strip().lower()

    options = [
        "TYPE s3",
        f"KEY_ID {_sql_quote(key_id)}",
        f"SECRET {_sql_quote(secret)}",
        f"REGION {_sql_quote(region)}",
        f"URL_STYLE {_sql_quote(url_style)}",
    ]

    inferred_ssl: bool | None = None
    if raw_endpoint:
        endpoint, inferred_ssl = _normalize_endpoint(raw_endpoint)
        options.append(f"ENDPOINT {_sql_quote(endpoint)}")

    if explicit_ssl in ("true", "1", "yes"):
        options.append("USE_SSL true")
    elif explicit_ssl in ("false", "0", "no"):
        options.append("USE_SSL false")
    elif inferred_ssl is not None:
        options.append(f"USE_SSL {'true' if inferred_ssl else 'false'}")

    secret_sql = f"CREATE OR REPLACE SECRET ducklake_s3 ({', '.join(options)});"
    try:
        con.execute(secret_sql)
    except duckdb.Error as exc:
        raise DuckLakeConfigError(
            f"Failed to configure S3/MinIO secret: {exc}\n"
            "Remediation: verify AWS_ENDPOINT_URL, AWS_REGION, S3_URL_STYLE "
            "('path' for MinIO, 'vhost' for AWS S3), and S3_USE_SSL."
        ) from exc

    logger.info("Configured DuckDB S3 secret for region=%s url_style=%s.", region, url_style)
    return True


def attach_ducklake(
    con: duckdb.DuckDBPyConnection,
    *,
    attach: str | None = None,
    data_path: str | None = None,
    alias: str = DEFAULT_CATALOG_ALIAS,
    read_only: bool = False,
) -> duckdb.DuckDBPyConnection:
    """Install/load DuckLake and attach the configured catalog to an existing connection."""
    resolved_attach = attach or os.getenv("DUCKLAKE_ATTACH") or DEFAULT_DUCKLAKE_ATTACH
    resolved_data_path = (
        data_path or os.getenv("DUCKLAKE_DATA_PATH") or DEFAULT_DUCKLAKE_DATA_PATH
    )
    safe_alias = _validate_identifier(alias)

    _ensure_local_paths(resolved_attach, resolved_data_path, read_only=read_only)
    _load_extension(con, "ducklake")

    if resolved_attach.startswith("ducklake:postgres:"):
        _load_extension(con, "postgres")

    if _is_object_store_path(resolved_data_path) or os.getenv("AWS_ACCESS_KEY_ID"):
        configure_object_store(con)

    attach_options = [f"DATA_PATH {_sql_quote(resolved_data_path)}"]
    if read_only:
        attach_options.append("READ_ONLY")

    sql = (
        f"ATTACH IF NOT EXISTS {_sql_quote(resolved_attach)} AS {safe_alias} "
        f"({', '.join(attach_options)});"
    )
    try:
        con.execute(sql)
    except duckdb.Error as exc:
        raise DuckLakeConfigError(
            f"Failed to attach DuckLake catalog with SQL: {sql}\n"
            f"Driver error: {exc}\n"
            "Remediation:\n"
            "  - Verify DUCKLAKE_ATTACH (e.g. 'ducklake:metadata.ducklake' or "
            "'ducklake:postgres:dbname=ducklake host=localhost user=ducklake password=ducklake').\n"
            "  - Verify DUCKLAKE_DATA_PATH is writable and matches the initialized catalog.\n"
            "  - For PostgreSQL, confirm the server is running and reachable.\n"
            "  - For S3/MinIO, verify AWS_* environment variables and bucket existence."
        ) from exc

    safe_attach = (
        resolved_attach.split("password=")[0] + "password=***"
        if "password=" in resolved_attach
        else resolved_attach
    )
    logger.debug(
        "Attached DuckLake alias=%s attach=%s data_path=%s read_only=%s.",
        safe_alias,
        safe_attach,
        resolved_data_path,
        read_only,
    )
    return con


def connect(
    read_only: bool = False,
    *,
    attach: str | None = None,
    data_path: str | None = None,
    alias: str = DEFAULT_CATALOG_ALIAS,
    database: str = ":memory:",
) -> duckdb.DuckDBPyConnection:
    """Create a DuckDB connection with DuckLake installed, loaded, and attached.

    Reads ``DUCKLAKE_ATTACH`` (default ``ducklake:metadata.ducklake``) and
    ``DUCKLAKE_DATA_PATH`` (default ``data/lake/``) when explicit values are omitted.
    """
    con = duckdb.connect(database=database)
    try:
        return attach_ducklake(
            con,
            attach=attach,
            data_path=data_path,
            alias=alias,
            read_only=read_only,
        )
    except Exception:
        con.close()
        raise


def ensure_medallion_schemas(
    con: duckdb.DuckDBPyConnection,
    *,
    alias: str = DEFAULT_CATALOG_ALIAS,
) -> None:
    """Create the bronze, silver, and gold schemas inside the attached catalog."""
    safe_alias = _validate_identifier(alias)
    for schema in ("bronze", "silver", "gold"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {safe_alias}.{schema};")
