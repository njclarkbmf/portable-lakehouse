"""Tests for DuckLake connection, idempotent attach, and error handling."""

from __future__ import annotations

from pathlib import Path

import pytest

from portable_lakehouse.ducklake import (
    DuckLakeConfigError,
    attach_ducklake,
    configure_object_store,
    connect,
    ensure_medallion_schemas,
)


def test_connect_attach_roundtrip_and_idempotency(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """connect() attaches a DuckLake catalog, persists tables, and re-attaches idempotently."""
    catalog_file = tmp_path / "metadata.ducklake"
    data_dir = tmp_path / "lake"
    attach_uri = f"ducklake:{catalog_file}"

    monkeypatch.setenv("DUCKLAKE_ATTACH", attach_uri)
    monkeypatch.setenv("DUCKLAKE_DATA_PATH", str(data_dir))
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)

    con = connect()
    try:
        ensure_medallion_schemas(con)
        con.execute("CREATE OR REPLACE TABLE lake.bronze.smoke AS SELECT 42 AS answer;")
        # Calling attach_ducklake again on the same connection must be a no-op.
        attach_ducklake(con, attach=attach_uri, data_path=str(data_dir), alias="lake")
        row = con.execute("SELECT answer FROM lake.bronze.smoke;").fetchone()
        assert row == (42,)
    finally:
        con.close()

    # Re-connecting from a brand-new connection must read the persisted table back.
    con_read = connect()
    try:
        row = con_read.execute("SELECT answer FROM lake.bronze.smoke;").fetchone()
        assert row == (42,)
    finally:
        con_read.close()


def test_configure_object_store_noop_without_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """configure_object_store returns False when AWS credentials are unset."""
    import duckdb

    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    con = duckdb.connect(":memory:")
    try:
        assert configure_object_store(con) is False
    finally:
        con.close()


def test_configure_object_store_incomplete_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """configure_object_store raises DuckLakeConfigError when only one credential is set."""
    import duckdb

    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "only-key-id")
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    con = duckdb.connect(":memory:")
    try:
        with pytest.raises(DuckLakeConfigError, match="Incomplete object-store credentials"):
            configure_object_store(con)
    finally:
        con.close()


def test_invalid_alias_raises_config_error(tmp_path: Path) -> None:
    """An invalid SQL alias fails fast with DuckLakeConfigError."""
    with pytest.raises(DuckLakeConfigError, match="Invalid SQL identifier"):
        connect(
            attach=f"ducklake:{tmp_path / 'bad.ducklake'}",
            data_path=str(tmp_path / "lake"),
            alias="1invalid-alias",
        )
