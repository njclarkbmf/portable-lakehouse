# Maintenance Guide

DuckLake stores metadata snapshots in SQL and immutable Parquet files in storage. Ongoing hygiene keeps catalog queries fast and storage spend bounded.

## 1. Snapshot Expiration

Execute [scripts/maintenance.sql](../scripts/maintenance.sql) on a regular schedule (daily or weekly):

```bash
make maintenance
# or:
python -m portable_lakehouse.cli maintain
```

The script performs:

```sql
CALL ducklake_expire_snapshots('lake', older_than => now() - INTERVAL '1 week');
CHECKPOINT lake;
```

Always preview changes on production catalogs first with `dry_run => true`:

```sql
CALL ducklake_expire_snapshots(
    'lake',
    dry_run => true,
    older_than => now() - INTERVAL '1 week'
);
```

### Choosing a Retention Window

| Environment | Recommended Window | Trade-Off |
| --- | --- | --- |
| Laptop / dev | `1 day` – `1 week` | Minimal disk usage, short rollback window. |
| Production batch | `1 week` – `30 days` | Balances time-travel recovery against storage cost. |
| Regulated / audit | `90 days`+ | Preserves long history; budget extra Parquet and catalog space. |

## 2. Compaction and Checkpoint

Frequent small appends accumulate tiny Parquet files and catalog metadata entries. Run `CHECKPOINT lake;` after bulk ingestion cycles or snapshot expiration to flush metadata and encourage cleaner file layouts. For tables with heavy overwrite churn, schedule periodic `CREATE OR REPLACE TABLE` rebuilds during low-traffic windows.

## 3. Catalog Database Backup Strategy

Loss of the **catalog** means losing table definitions and pointers to Parquet files (even if Parquet files remain in object storage). Treat the catalog database as critical state:

- **Laptop (`metadata.ducklake`)**: Version source code/models in Git; treat local catalog state as reproducible from raw inputs.
- **PostgreSQL 16 (on-prem)**: Run daily `pg_dump` snapshots to off-host object storage and enable WAL archiving where RPO < 24h is required:

```bash
pg_dump --format=custom --file="ducklake-$(date -u +%Y%m%d).dump" "$POSTGRES_URI"
```

- **Managed PostgreSQL (cloud)**: Enable automated daily backups and point-in-time recovery (PITR) for at least 14–30 days.
- **Restore drills**: Quarterly, restore the latest backup into a scratch database and verify `SELECT COUNT(*) FROM lake.gold.fct_orders;`.

## 4. Monitoring Queries

Run these diagnostic queries from DuckDB or PostgreSQL to track catalog health:

```sql
-- List attached DuckLake tables and schemas
SELECT table_catalog, table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_catalog = 'lake'
ORDER BY table_schema, table_name;

-- Check Gold table freshness and volume
SELECT
    MIN(order_date) AS min_order_date,
    MAX(order_date) AS max_order_date,
    SUM(order_count) AS total_orders,
    SUM(revenue) AS total_revenue
FROM lake.gold.fct_orders;
```

Track these operational signals in your monitoring stack:
- Catalog database disk usage and connection count.
- Object-storage bucket size and PUT/GET request volume.
- Dagster run duration, failure rate, and retry count.
- Worker container peak RSS memory and spill directory utilization.
