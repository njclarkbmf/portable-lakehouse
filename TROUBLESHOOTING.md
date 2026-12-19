# Troubleshooting

Common failure modes when running `portable-lakehouse`, with symptoms, causes, and copy-pasteable fixes.

## 1. Catalog Version Mismatch

**Symptom:** `duckdb.InvalidInputException` or DuckLake error reporting an incompatible catalog schema version after upgrading `duckdb` or the `ducklake` extension.

**Cause:** The catalog metadata file or PostgreSQL schema was created by an older or newer DuckLake extension version.

**Fix:** Check installed versions and either align the DuckDB version or attach with a fresh catalog during testing:

```bash
python -c "import duckdb; print(duckdb.__version__)"
python -c "import duckdb; c=duckdb.connect(); c.execute('LOAD ducklake;'); print(c.execute(\"SELECT extension_version FROM duckdb_extensions() WHERE extension_name='ducklake'\").fetchall())"
# For local dev resets only (deletes local catalog metadata):
rm -f metadata.ducklake metadata.ducklake.wal
python -m portable_lakehouse.cli ingest
```

## 2. Read-Only Migration Failure

**Symptom:** `Cannot execute statement of type "ALTER" on read-only connection` or DuckLake refuses to upgrade catalog metadata when attaching with `read_only=True`.

**Cause:** Opening an older catalog in read-only mode prevents DuckLake from applying internal schema migrations.

**Fix:** Attach once in read-write mode to complete migration, then switch readers back to read-only:

```bash
python -c "from portable_lakehouse.ducklake import connect; c = connect(read_only=False); c.close()"
python -c "from portable_lakehouse.ducklake import connect; c = connect(read_only=True); print(c.execute('SHOW ALL TABLES').fetchall()); c.close()"
```

## 3. Empty Catalog After Attaching to PostgreSQL

**Symptom:** `SHOW TABLES FROM lake` returns no rows after switching `DUCKLAKE_ATTACH` from `metadata.ducklake` to `ducklake:postgres:...`.

**Cause:** Changing the catalog pointer switches to a brand-new empty PostgreSQL metadata database; local metadata is not migrated automatically.

**Fix:** Verify the PostgreSQL connection string, bootstrap the medallion schemas, and run ingestion + dbt build:

```bash
export DUCKLAKE_ATTACH="ducklake:postgres:dbname=ducklake host=localhost port=5432 user=ducklake password=ducklake"
export DUCKLAKE_METADATA="$DUCKLAKE_ATTACH"
python scripts/bootstrap_catalog.py
python -m portable_lakehouse.cli ingest
python -m portable_lakehouse.cli build --target prod
```

## 4. S3 / MinIO Credentials or Endpoint Error

**Symptom:** `HTTP Error: Unable to connect to URL` or `403 Forbidden` when reading or writing Parquet files under `s3://...`.

**Cause:** Missing `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`, wrong `S3_URL_STYLE` (`vhost` instead of `path` for MinIO), or `USE_SSL true` against a plain HTTP endpoint.

**Fix:** Export matching MinIO/S3 settings and re-run `doctor`:

```bash
export AWS_ACCESS_KEY_ID="minioadmin"
export AWS_SECRET_ACCESS_KEY="minioadmin"
export AWS_ENDPOINT_URL="localhost:9000"
export AWS_REGION="us-east-1"
export S3_URL_STYLE="path"
export S3_USE_SSL="false"
python -m portable_lakehouse.cli doctor
```

## 5. dbt Cannot Find DuckLake Tables

**Symptom:** `Catalog Error: Table with name orders does not exist` or `Schema lake.bronze does not exist` during `dbt build`.

**Cause:** Bronze ingestion has not run yet, or `DUCKLAKE_METADATA` in dbt points to a different catalog file than `DUCKLAKE_ATTACH` used during ingestion.

**Fix:** Align both env vars and run ingestion before `dbt build`:

```bash
export DUCKLAKE_ATTACH="ducklake:$(pwd)/metadata.ducklake"
export DUCKLAKE_METADATA="$DUCKLAKE_ATTACH"
export DUCKLAKE_DATA_PATH="$(pwd)/data/lake/"
python -m portable_lakehouse.cli ingest
python -m portable_lakehouse.cli build
```

## 6. DuckDB Extensions Not Loading in dbt v2

**Symptom:** dbt fails to recognize `ducklake` syntax or reports `extension "ducklake" not loaded` when running with newer dbt Fusion / v2 engines.

**Cause:** dbt v2 manages catalog configuration via `catalogs.yml` rather than legacy `profiles.yml` `extensions:` + `attach:` blocks, or extensions are not pre-installed in the runtime environment.

**Fix:** Verify you are using `dbt-duckdb` (`dbt --version`) and pre-install extensions explicitly:

```bash
dbt --version
python -c "import duckdb; duckdb.execute('INSTALL ducklake; LOAD ducklake; INSTALL postgres; INSTALL httpfs;')"
```

If evaluating dbt v2, configure the catalog explicitly in a `catalogs.yml` file pointing to the same `metadata_path` and `data_path`.

## 7. `:memory:` Confusion

**Symptom:** Tables created in one command or Dagster asset disappear in the next command or `dbt build`.

**Cause:** `:memory:` is only the ephemeral compute database. If `DUCKLAKE_ATTACH` is omitted or set to `ducklake::memory:`, the catalog metadata itself is discarded when the process exits.

**Fix:** Keep `DAGSTER_DUCKDB_DATABASE=:memory:` for the compute runner, but always point `DUCKLAKE_ATTACH` and `DUCKLAKE_METADATA` to a persistent file or PostgreSQL database:

```bash
export DAGSTER_DUCKDB_DATABASE=":memory:"
export DUCKLAKE_ATTACH="ducklake:metadata.ducklake"
export DUCKLAKE_METADATA="ducklake:metadata.ducklake"
```

## 8. High-Concurrency Write Contention

**Symptom:** `IO Error: Could not set lock on file "metadata.ducklake"` or transaction serialization conflicts under parallel writers.

**Cause:** A file-backed `metadata.ducklake` catalog supports only one writer process at a time, and concurrent updates to the same table can conflict.

**Fix:** Switch the catalog plane to PostgreSQL 16 and serialize writes to each table in Dagster:

```bash
make compose-up
export DUCKLAKE_ATTACH="ducklake:postgres:dbname=ducklake host=localhost port=5432 user=ducklake password=ducklake"
export DUCKLAKE_METADATA="$DUCKLAKE_ATTACH"
python -m portable_lakehouse.cli doctor
```

## 9. Maintenance Does Not Reclaim Disk Space

**Symptom:** After running `DELETE` or `CREATE OR REPLACE TABLE`, `data/lake/` or the S3 bucket size stays the same even after running `scripts/maintenance.sql`.

**Cause:** DuckLake retains unreferenced Parquet files for active snapshots inside the retention window (default `INTERVAL '1 week'` in `scripts/maintenance.sql`).

**Fix:** Preview expiring snapshots with `dry_run => true`, then adjust the interval if immediate cleanup is intended:

```bash
python -c "
from portable_lakehouse.ducklake import connect
c = connect()
print(c.execute(\"CALL ducklake_expire_snapshots('lake', dry_run => true, older_than => now() - INTERVAL '0 days');\").fetchall())
c.execute(\"CALL ducklake_expire_snapshots('lake', older_than => now() - INTERVAL '0 days');\")
c.execute('CHECKPOINT lake;')
c.close()
"
```
