# Migration from Databricks

This guide maps Databricks lakehouse components to `portable-lakehouse` equivalents and outlines a low-risk, five-phase migration strategy.

## Component Mapping

| Databricks Component | `portable-lakehouse` Equivalent | Notes |
| --- | --- | --- |
| Delta Lake | DuckLake (SQL catalog + Parquet) | ACID snapshots and time travel managed in SQL instead of `_delta_log/` JSON files. |
| Unity Catalog | PostgreSQL 16 DuckLake catalog | Standard SQL namespaces (`lake.bronze`, `lake.silver`, `lake.gold`) with PostgreSQL RBAC and backups. |
| Apache Spark / Photon | Embedded DuckDB | Vectorized in-process SQL engine; zero cluster spin-up latency. |
| Delta Live Tables (DLT) | `dbt-duckdb` + Dagster OSS | Declarative SQL models, data quality tests, and asset lineage. |
| Databricks Notebooks | Versioned Python modules & scripts | Testable under `pytest`, linted with `ruff` and `mypy`, reviewed in Git PRs. |
| Databricks Jobs / Workflows | Dagster OSS schedules & sensors | Asset-aware orchestration with retries, backfills, and observability. |
| DBFS / Unity Volumes | Local disk / MinIO / S3 / GCS / Azure Blob | Addressed uniformly via `DUCKLAKE_DATA_PATH`. |
| Cluster Policies / Pools | Container CPU/RAM limits | Standard Kubernetes resource requests and limits. |

## Phased Migration Plan

### Phase 0: Local Proof of Concept (1-2 weeks)

**Goal:** Validate workload fidelity, SQL parity, and team ergonomics on a laptop with zero infrastructure spend.

1. Clone `portable-lakehouse` and run the sample pipeline (`make install && make doctor && make ingest && make dbt-build`).
2. Select one representative Bronze -> Silver -> Gold domain (for example, orders or billing).
3. Export a sanitized snapshot from Databricks to Parquet or CSV.
4. Port transformation SQL into `dbt_project/models/` and compare Gold row counts and sums against Databricks outputs.
5. Measure wall-clock runtime and peak memory on a single developer machine.

**Exit criteria:** Parity checks match to expected rounding precision and unit tests pass via `pytest -q`.

### Phase 1: Coexistence via Read-Only Integration (2-4 weeks)

**Goal:** Read existing Delta/Unity tables directly from DuckDB without disrupting production Databricks jobs.

1. Use DuckDB's `delta` and `unity_catalog` extensions (or read underlying cloud Parquet paths directly) to consume certified Databricks tables as read-only inputs.
2. Run shadow `dbt-duckdb` builds targeting a staging DuckLake catalog (`lake_shadow`).
3. Automate daily diff checks comparing row counts, null rates, and aggregate totals between Databricks Gold and DuckLake Gold.
4. Document any Spark-only UDFs or complex nested-type functions requiring SQL translation.

**Exit criteria:** 14 consecutive days of zero unexplained drift between shadow and production outputs.

### Phase 2: Transform and Orchestration Move (3-6 weeks)

**Goal:** Move SQL transformations, tests, and scheduling to `dbt-duckdb` + Dagster while keeping existing cloud storage intact.

1. Stand up Dagster OSS (webserver + daemon) backed by PostgreSQL for Dagster run storage.
2. Move non-streaming batch transformations from DLT / Databricks Jobs into `dbt_project/models/`.
3. Attach Dagster schedules and freshness checks to match existing SLAs.
4. Repoint non-critical BI dashboards to read DuckLake Gold outputs (or Parquet exports).
5. Decommission migrated Databricks Job schedules after a defined rollback window.

**Exit criteria:** Dagster owns end-to-end orchestration for migrated domains and meets SLA targets.

### Phase 3: Storage and Catalog Move (4-8 weeks)

**Goal:** Replace Delta/Unity Catalog ownership with a production PostgreSQL DuckLake catalog and dedicated Parquet bucket/prefix.

1. Provision managed PostgreSQL 16 (with automated backups and point-in-time recovery) for the DuckLake catalog.
2. Create dedicated object storage prefixes (e.g., `s3://org-lakehouse-prod/lake/`) with least-privilege IAM roles.
3. Backfill historical partitions from Delta tables into DuckLake Bronze/Gold tables using idempotent chunked loads.
4. Cut over BI consumers and downstream exports from Unity Catalog tables to the DuckLake catalog or published Parquet views.
5. Retain read-only Databricks backups until compliance retention requirements expire.

**Exit criteria:** Production writes and reads no longer depend on Databricks SQL warehouses or Unity Catalog.

### Phase 4: Harden and Operate (Ongoing)

**Goal:** Make the platform boring, observable, and cost-predictable.

1. Schedule regular execution of `scripts/maintenance.sql` (`ducklake_expire_snapshots` + `CHECKPOINT lake;`).
2. Configure automated PostgreSQL catalog backups and periodically test full restores into a scratch database.
3. Enforce CI quality gates (`ruff`, `mypy`, `pytest`, `dbt build`) and `pre-commit` hooks including secret scanning.
4. Monitor catalog table growth, object-storage byte count, Dagster run durations, and peak worker memory.
5. Right-size container memory and CPU limits based on observed DuckDB spill metrics.
6. Document runbooks in [TROUBLESHOOTING.md](../TROUBLESHOOTING.md) and [maintenance.md](maintenance.md).

## What Should Stay on Spark / Databricks?

Do not force every workload onto embedded DuckDB. Consider keeping or routing workloads elsewhere when:

- Single-table transforms routinely exceed available memory plus local NVMe spill capacity on one large node.
- Low-latency continuous streaming (`< 10s` end-to-end) with high-frequency small commits is required.
- Multiple external teams require native JVM/Spark or Snowflake managed-catalog write interoperability.

## Migration Checklist

- [ ] Inventory all Databricks Jobs, DLT pipelines, notebooks, and Unity Catalog tables.
- [ ] Classify workloads into DuckDB-fit batch, large-node batch, and streaming/exception.
- [ ] Stand up PostgreSQL 16 + object storage and verify connectivity with `cli doctor`.
- [ ] Complete shadow parity validation for at least one billing/reporting cycle.
- [ ] Migrate orchestration and transformations before cutting over storage/catalog.
- [ ] Schedule snapshot expiration, catalog backups, and restore drills.
