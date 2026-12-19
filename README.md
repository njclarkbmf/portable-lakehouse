# portable-lakehouse

A production-quality, open-source reference implementation of a **medallion-architecture lakehouse** built on **DuckDB + DuckLake + dbt + Dagster** that runs unchanged on a laptop, on-premise, and any cloud.

The only deployment variables are:
- **`DUCKLAKE_ATTACH`** (`DUCKLAKE_METADATA` in dbt) — where the catalog database lives.
- **`DUCKLAKE_DATA_PATH`** — where Parquet data files live.

## Architecture

```text
+-------------------------------------------------------------------------+
|                        Orchestration: Dagster OSS                       |
|   bronze_orders   bronze_customers   --->   dbt_assets (Silver / Gold)  |
+-------------------------------------------------------------------------+
                                   |
                                   v
+-------------------------------------------------------------------------+
|                        Compute: Embedded DuckDB                         |
|                    (single SQL engine, zero cluster)                    |
+-------------------------------------------------------------------------+
                |                                        |
                v                                        v
+-------------------------------+        +-------------------------------+
|  Catalog Plane (DuckLake)     |        |  Storage Plane (Parquet)      |
|  - Laptop: metadata.ducklake  |        |  - Laptop: data/lake/         |
|  - On-prem: PostgreSQL 16     |        |  - On-prem: NFS / MinIO       |
|  - Cloud: Managed PostgreSQL  |        |  - Cloud: S3 / GCS / Azure    |
+-------------------------------+        +-------------------------------+

Medallion layers inside catalog `lake`:
  lake.bronze  ->  lake.silver (views)  ->  lake.gold (tables)
```

## Quick Start (Laptop Default)

```bash
git clone https://github.com/acme-data/portable-lakehouse.git
cd portable-lakehouse
python3 -m venv .venv
source .venv/bin/activate
make install
cp .env.example .env
make doctor
make ingest && make dbt-build
make test
```

Launch the Dagster UI to inspect asset lineage and run materializations:

```bash
make dagster-dev
```

## Quick Start (PostgreSQL 16 + MinIO)

```bash
make compose-up
export DUCKLAKE_ATTACH="ducklake:postgres:dbname=ducklake host=localhost port=5432 user=ducklake password=ducklake"
export DUCKLAKE_METADATA="$DUCKLAKE_ATTACH"
export DUCKLAKE_DATA_PATH="s3://lakehouse/data/"
export DBT_TARGET="prod"
export AWS_ACCESS_KEY_ID="minioadmin"
export AWS_SECRET_ACCESS_KEY="minioadmin"
export AWS_ENDPOINT_URL="localhost:9000"
export AWS_REGION="us-east-1"
export S3_URL_STYLE="path"
export S3_USE_SSL="false"

python -m portable_lakehouse.cli doctor
python -m portable_lakehouse.cli ingest
python -m portable_lakehouse.cli build --target prod
```

Stop the local stack when finished:

```bash
make compose-down
```

## Key Design Decisions

| Concern | Choice | Why |
| --- | --- | --- |
| Table format & catalog | DuckLake | Replaces Delta Lake + Unity Catalog with a single SQL-backed catalog and Parquet files. |
| Compute engine | Embedded DuckDB | Eliminates cluster startup, JVM overhead, and driver/executor drift. |
| Transforms | `dbt-duckdb` | Standard SQL modeling, lineage, and data quality tests (`not_null`, `unique`, `accepted_values`). |
| Orchestration | Dagster OSS | Unified asset graph spanning Python ingestion and dbt models. |
| Portability | Env vars only | Same SQL, models, and Python package across laptop, on-prem, and cloud. |
| Packaging | `pip` + `pyproject.toml` | Zero proprietary package managers; clean editable installs and CI caching. |

## Documentation

- [Installation Guide](INSTALL.md)
- [Troubleshooting](TROUBLESHOOTING.md)
- [Architecture](docs/architecture.md)
- [Migration from Databricks](docs/migration-from-databricks.md)
- [Deployment](docs/deployment.md)
- [Maintenance](docs/maintenance.md)
- [Contributing](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Changelog](CHANGELOG.md)

## License

Licensed under the [Apache License 2.0](LICENSE).
