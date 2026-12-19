# Installation Guide

This guide covers setting up `portable-lakehouse` on a laptop, with Docker Compose (PostgreSQL 16 + MinIO), and notes for production deployments.

## Prerequisites

- Python **3.11** or **3.12**
- `git` and `make`
- Internet access once to install Python packages and the DuckDB `ducklake` extension
- Docker Engine + Docker Compose v2 (only required for the PostgreSQL + MinIO stack)

## 1. Create a Virtual Environment and Install Dependencies

```bash
git clone https://github.com/acme-data/portable-lakehouse.git
cd portable-lakehouse
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt
pip install --no-deps -e .
```

Equivalently, use `make install`.

## 2. Install the DuckLake Extension

The first time `connect()` or `doctor` runs, it executes `INSTALL ducklake; LOAD ducklake;`. To pre-warm the extension explicitly (for example, while building an air-gapped image):

```bash
python -c "import duckdb; duckdb.execute('INSTALL ducklake; LOAD ducklake;')"
```

For PostgreSQL catalogs and S3/MinIO object storage, also pre-warm `postgres` and `httpfs`:

```bash
python -c "import duckdb; duckdb.execute('INSTALL postgres; INSTALL httpfs;')"
```

## 3. Configure Environment Variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `DUCKLAKE_ATTACH` | `ducklake:metadata.ducklake` | Catalog connection string for Python/Dagster |
| `DUCKLAKE_METADATA` | `ducklake:metadata.ducklake` | Catalog connection string for `dbt_project/profiles.yml` |
| `DUCKLAKE_DATA_PATH` | `data/lake/` | Root path for Parquet files (`s3://...` in cloud/MinIO) |
| `DAGSTER_DUCKDB_DATABASE` | `:memory:` | DuckDB runner database for `DuckDBResource` |
| `DBT_TARGET` | `dev` | dbt target (`dev` for laptop, `prod` for PostgreSQL + S3/MinIO) |
| `AWS_ACCESS_KEY_ID` | *(unset)* | S3/MinIO access key |
| `AWS_SECRET_ACCESS_KEY` | *(unset)* | S3/MinIO secret key |
| `AWS_ENDPOINT_URL` | *(unset)* | Custom endpoint for MinIO/R2 (e.g. `localhost:9000`) |
| `AWS_REGION` | `us-east-1` | S3 region |
| `S3_URL_STYLE` | `path` | `path` for MinIO, `vhost` for AWS S3 |
| `S3_USE_SSL` | *(inferred)* | `false` for local HTTP MinIO, `true` for TLS endpoints |

Never commit `.env` or real credentials.

## 4. Optional: Start the PostgreSQL + MinIO Stack

```bash
make compose-up
```

This starts:
- `postgres:16` on `localhost:5432` (database/user/password `ducklake`)
- `minio/minio` on `localhost:9000` (API) and `localhost:9001` (console)
- `minio-init` which idempotently creates the `lakehouse` bucket

## 5. Verify the Installation

```bash
python -m portable_lakehouse.cli doctor
python scripts/bootstrap_catalog.py
python -m portable_lakehouse.cli ingest
python -m portable_lakehouse.cli build
pytest -q
```

If using the dbt packages declared in `dbt_project/packages.yml`, run:

```bash
dbt deps --project-dir dbt_project --profiles-dir dbt_project
```

## Production Notes

- Prefer IAM roles or workload identity over static `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` keys.
- Pre-install DuckDB extensions inside your container image build step so runtime tasks do not depend on outbound internet access.
- Back up the PostgreSQL catalog database regularly; see [docs/maintenance.md](docs/maintenance.md).
- Pin exact package versions in a lockfile derived from `pip freeze` for reproducible releases.
