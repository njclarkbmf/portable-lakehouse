# Architecture

`portable-lakehouse` separates a medallion data platform into three independent planes so the exact same Python code, SQL models, and orchestration graph run on a laptop, on-premise, or in any cloud.

## Three-Plane Architecture

| Plane | Laptop Default | On-Premise | Cloud |
| --- | --- | --- | --- |
| **Catalog** | DuckDB file (`metadata.ducklake`) | PostgreSQL 16 | Managed PostgreSQL (RDS / Cloud SQL / Flexible Server) |
| **Storage** | Local disk (`data/lake/`) | NFS / block storage / MinIO | S3 / GCS / Azure Blob |
| **Compute** | Embedded DuckDB | Embedded DuckDB in containers | Embedded DuckDB in orchestrated tasks |
| **Transform** | `dbt-duckdb` | `dbt-duckdb` | `dbt-duckdb` |
| **Orchestrate** | Dagster OSS | Dagster OSS | Dagster OSS |

Only two configuration values change across environments:
1. `DUCKLAKE_ATTACH` / `DUCKLAKE_METADATA` (the catalog database location)
2. `DUCKLAKE_DATA_PATH` (the Parquet storage root)

## Medallion Layers

All layers reside inside the single attached DuckLake catalog aliased as `lake`:

- **Bronze (`lake.bronze`)**: Raw, idempotently replaced source tables loaded by Dagster Python assets (`bronze_orders`, `bronze_customers`).
- **Silver (`lake.silver`)**: dbt views applying type casting, trimming, deduplication, and enrichment (`stg_orders`, `stg_customers`, `int_orders_enriched`).
- **Gold (`lake.gold`)**: Materialized dbt fact tables optimized for downstream BI and reporting (`fct_orders`).

## Why DuckLake Replaces Delta Lake + Unity Catalog

Traditional lakehouse stacks split table state across two layers:
1. JSON transaction logs stored in object storage (`_delta_log/`) to provide ACID snapshots.
2. A separate catalog service (such as Unity Catalog or Hive Metastore) to manage namespaces, permissions, and table discovery.

**DuckLake** stores table metadata, schemas, snapshot history, and file pointers directly inside a standard SQL database (DuckDB file locally, PostgreSQL in shared environments) while storing table data as immutable Parquet files. That yields:

- **Single ACID boundary**: Multi-table and multi-row commits happen in a normal SQL transaction rather than eventual-consistency log replay.
- **Zero JVM / metastore sprawl**: Reuse an existing PostgreSQL instance instead of operating Spark + HMS + Trino clusters.
- **Portable cold starts**: DuckDB reads metadata over SQL and streams only the pruned Parquet files needed for a query.
- **Open data format**: All underlying table data stays in standard Apache Parquet.

## Architectural Trade-Offs

| Trade-Off | Impact | Mitigation |
| --- | --- | --- |
| **Single-writer catalog bottleneck** | File-backed `metadata.ducklake` allows only one writer process; even on PostgreSQL, heavy concurrent OLTP-style writers contend on catalog rows. | Use PostgreSQL for multi-process workloads, batch writes via Dagster, and avoid streaming row-by-row inserts. |
| **Parquet scan patterns** | Many small appends create tiny Parquet files that increase object-storage LIST/GET latency. | Batch ingestions, run periodic maintenance (`scripts/maintenance.sql`), and materialize Gold tables cleanly. |
| **Embedded compute ceiling** | Single-node DuckDB is bound by one host's RAM and local spill disk. | Size worker pods appropriately, push aggregations early, and add horizontal engines only when data exceeds single-node economics. |
| **Ecosystem maturity** | DuckLake is newer than Delta/Iceberg for cross-engine writers (e.g., Spark, Snowflake). | Export Gold marts as plain Parquet or replicate selectively during coexistence phases. |
