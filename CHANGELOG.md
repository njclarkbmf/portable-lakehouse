# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-19

### Added

- Initial open-source reference implementation of `portable-lakehouse`.
- Three-plane environment-driven configuration (`config.py`) supporting laptop defaults, PostgreSQL 16 + MinIO, and managed cloud deployments.
- DuckLake connection and S3/MinIO secret configuration module (`ducklake.py`) with actionable `DuckLakeConfigError` messages.
- Idempotent Bronze ingestion assets (`bronze_orders`, `bronze_customers`) using `dagster-duckdb` (`ingestion.py`).
- Dagster `Definitions` wiring Bronze assets and `lakehouse_dbt_assets` (`definitions.py`).
- `argparse` CLI (`cli.py`) with `ingest`, `build`, `maintain`, and `doctor` subcommands.
- Medallion `dbt-duckdb` project (`stg_orders`, `stg_customers`, `int_orders_enriched`, `fct_orders`) with schema tests and custom schema naming macro.
- Sample deterministic datasets (`data/sample_orders.csv`, `data/sample_customers.csv`) and helper scripts (`bootstrap_catalog.py`, `seed_sample_data.py`, `maintenance.sql`).
- `Dockerfile`, `docker-compose.yml` (PostgreSQL 16 + MinIO + bucket initializer), and `Makefile`.
- `pytest` suite covering DuckLake connections, Bronze ingestion, and end-to-end `dbt build`.
- GitHub Actions CI (`ci.yml`) and release archive (`release.yml`) workflows.
- Complete documentation: `README.md`, `INSTALL.md`, `TROUBLESHOOTING.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, and `docs/`.
