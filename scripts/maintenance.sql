-- DuckLake catalog maintenance script.
--
-- Snapshot retention trade-offs:
--   DuckLake keeps historical metadata snapshots and unreferenced Parquet files
--   so queries can time-travel and recover from bad writes. Keeping snapshots
--   forever increases catalog size and object-storage costs. Expiring snapshots
--   older than a chosen retention window frees orphaned data files once no live
--   snapshot references them, at the cost of no longer being able to query
--   table state earlier than that cutoff.
--
--   Typical windows:
--     - Laptop / dev:     INTERVAL '1 day'  to '1 week'
--     - Production batch: INTERVAL '1 week' to '30 days'
--     - Regulated audit:  INTERVAL '90 days'+ (or archive snapshots externally)
--
-- Preview deletions first without modifying state:
--   CALL ducklake_expire_snapshots('lake', dry_run => true, older_than => now() - INTERVAL '1 week');

CALL ducklake_expire_snapshots('lake', older_than => now() - INTERVAL '1 week');

CHECKPOINT lake;
