"""Command-line interface for portable-lakehouse."""

from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb

from portable_lakehouse.config import load_config
from portable_lakehouse.ducklake import DuckLakeConfigError, connect
from portable_lakehouse.ingestion import run_bronze_ingestion

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CheckResult:
    """Single diagnostic check result for ``doctor``."""

    name: str
    passed: bool
    detail: str


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def _format_check_table(results: Sequence[CheckResult]) -> str:
    name_width = max((len(r.name) for r in results), default=10)
    status_width = 6
    lines = [
        f"{'CHECK'.ljust(name_width)}  {'STATUS'.ljust(status_width)}  DETAIL",
        f"{'-' * name_width}  {'-' * status_width}  {'-' * 40}",
    ]
    for result in results:
        status = "PASS" if result.passed else "FAIL"
        line = (
            f"{result.name.ljust(name_width)}  "
            f"{status.ljust(status_width)}  "
            f"{result.detail}"
        )
        lines.append(line)
    return "\n".join(lines) + "\n"


def _cmd_ingest(args: argparse.Namespace) -> int:
    csv_path = Path(args.orders_csv) if args.orders_csv else None
    counts = run_bronze_ingestion(csv_path)
    summary = ", ".join(f"{name}={count}" for name, count in counts.items())
    sys.stdout.write(f"Ingestion complete: {summary}\n")
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    config = load_config()
    target = args.target or config.dbt_target
    cmd = [
        "dbt",
        "build",
        "--project-dir",
        str(config.dbt_project_dir),
        "--profiles-dir",
        str(config.dbt_project_dir),
        "--target",
        target,
    ]
    logger.info("Running command: %s", " ".join(cmd))
    try:
        completed = subprocess.run(cmd, env=config.to_dbt_env(), check=False)
    except FileNotFoundError:
        sys.stderr.write(
            "Error: 'dbt' executable not found on PATH.\n"
            "Remediation: activate your virtualenv and run "
            "`pip install -r requirements.txt`.\n"
        )
        return 1
    return completed.returncode


def _cmd_maintain(args: argparse.Namespace) -> int:
    config = load_config()
    sql_path = Path(args.sql_file) if args.sql_file else config.maintenance_sql_path
    if not sql_path.is_file():
        sys.stderr.write(f"Error: maintenance SQL file not found: {sql_path}\n")
        return 1

    sql = sql_path.read_text(encoding="utf-8")
    con = connect(
        attach=config.ducklake_attach,
        data_path=config.ducklake_data_path,
        alias=config.catalog_alias,
    )
    try:
        con.execute(sql)
    finally:
        con.close()

    sys.stdout.write(f"Maintenance complete: {sql_path}\n")
    return 0


def _check_python_version() -> CheckResult:
    ver = sys.version_info
    detail = f"{ver.major}.{ver.minor}.{ver.micro}"
    return CheckResult("Python >= 3.11", ver >= (3, 11), detail)


def _check_duckdb_version() -> CheckResult:
    return CheckResult("DuckDB version", True, duckdb.__version__)


def _check_ducklake_extension() -> CheckResult:
    con = duckdb.connect(":memory:")
    try:
        con.execute("LOAD ducklake;")
        return CheckResult("DuckLake extension", True, "loaded from local cache")
    except duckdb.Error:
        try:
            con.execute("INSTALL ducklake; LOAD ducklake;")
            return CheckResult("DuckLake extension", True, "installed and loaded")
        except duckdb.Error as exc:
            return CheckResult(
                "DuckLake extension",
                False,
                f"unable to install/load ({exc}); run INSTALL ducklake online once",
            )
    finally:
        con.close()


def _check_catalog_reachability() -> CheckResult:
    config = load_config()
    try:
        con = connect(
            attach=config.ducklake_attach,
            data_path=config.ducklake_data_path,
            alias=config.catalog_alias,
        )
        try:
            con.execute(
                "SELECT 1 FROM information_schema.schemata "
                f"WHERE catalog_name = '{config.catalog_alias}';"
            )
        finally:
            con.close()
        return CheckResult("Catalog reachable", True, config.ducklake_attach)
    except DuckLakeConfigError as exc:
        return CheckResult("Catalog reachable", False, str(exc).splitlines()[0])


def _check_data_path_writable() -> CheckResult:
    config = load_config()
    if config.is_object_store_data_path:
        has_creds = bool(os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"))
        detail = (
            f"{config.ducklake_data_path} (credentials present)"
            if has_creds
            else f"{config.ducklake_data_path} (set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY)"
        )
        return CheckResult("Data path writable", has_creds, detail)

    data_dir = Path(config.ducklake_data_path)
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=data_dir, prefix=".doctor_", delete=True) as tmp:
            tmp.write(b"ok")
            tmp.flush()
        return CheckResult("Data path writable", True, str(data_dir.resolve()))
    except OSError as exc:
        return CheckResult("Data path writable", False, f"{data_dir}: {exc}")


def _cmd_doctor(_: argparse.Namespace) -> int:
    results = [
        _check_python_version(),
        _check_duckdb_version(),
        _check_ducklake_extension(),
        _check_catalog_reachability(),
        _check_data_path_writable(),
    ]
    sys.stdout.write(_format_check_table(results))
    return 0 if all(r.passed for r in results) else 1


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="portable-lakehouse",
        description="Portable medallion lakehouse CLI (DuckDB + DuckLake + dbt + Dagster).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest_parser = subparsers.add_parser("ingest", help="Run Bronze ingestion assets.")
    ingest_parser.add_argument(
        "--orders-csv",
        default=None,
        help="Optional override path for the orders CSV input file.",
    )
    ingest_parser.set_defaults(func=_cmd_ingest)

    build_parser_cmd = subparsers.add_parser("build", help="Run dbt build for Silver and Gold.")
    build_parser_cmd.add_argument(
        "--target",
        default=None,
        help="Optional dbt target override (default: DBT_TARGET or 'dev').",
    )
    build_parser_cmd.set_defaults(func=_cmd_build)

    maintain_parser = subparsers.add_parser("maintain", help="Run DuckLake maintenance SQL.")
    maintain_parser.add_argument(
        "--sql-file",
        default=None,
        help="Optional override path to maintenance SQL script.",
    )
    maintain_parser.set_defaults(func=_cmd_maintain)

    doctor_parser = subparsers.add_parser("doctor", help="Run environment health checks.")
    doctor_parser.set_defaults(func=_cmd_doctor)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for ``python -m portable_lakehouse.cli``."""
    config = load_config()
    _configure_logging(config.log_level)
    parser = build_parser()
    args = parser.parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
