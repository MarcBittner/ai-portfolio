-- Read-only. Run it with a role that has pg_monitor, in the database whose dead rows stay:
--   psql -XAt -d yourdb -f snapshot.sql
-- It needs PostgreSQL 14 or newer and returns one line of JSON: names of roles, applications, tables and slots, and no query text.
SELECT json_build_object(
  'v', 1,
  'database', current_database(),
  'in_recovery', pg_is_in_recovery(),
  'sees_all', pg_has_role(current_user, 'pg_read_all_stats', 'USAGE'),
  'server_version', current_setting('server_version_num')::int,
  'top_xid', t.top::text,
  'top_age', age(t.top::xid),
  'frozen_age', (SELECT age(datfrozenxid) FROM pg_database WHERE datname = current_database()),
  'oldest', (SELECT json_build_object('name', datname, 'age', age(datfrozenxid))
    FROM pg_database ORDER BY age(datfrozenxid) DESC, datname = current_database() DESC LIMIT 1),
  'uses_slot', CASE WHEN pg_is_in_recovery() THEN current_setting('primary_slot_name') END,
  'freeze_max_age', current_setting('autovacuum_freeze_max_age')::bigint,
  'defer_cleanup_age', coalesce(current_setting('vacuum_defer_cleanup_age', true), '0')::bigint,
  'sessions', (SELECT coalesce(json_agg(json_build_object(
      'pid', a.pid, 'database', a.datname, 'user', a.usename, 'app', a.application_name,
      'state', a.state, 'type', a.backend_type,
      'started', (extract(epoch FROM a.backend_start) * 1000000)::bigint,
      'xid_age', age(a.backend_xid), 'xmin_age', age(a.backend_xmin),
      'open_seconds', greatest(0, extract(epoch FROM clock_timestamp() - a.xact_start))::bigint,
      'vacuuming', EXISTS (SELECT FROM pg_stat_progress_vacuum v WHERE v.pid = a.pid))), '[]')
    FROM pg_stat_activity a
    WHERE a.pid <> pg_backend_pid() AND a.datname IS NOT NULL AND a.backend_type <> 'walsender'
      AND (a.backend_xid IS NOT NULL OR a.backend_xmin IS NOT NULL OR a.state LIKE 'idle in transaction%')),
  'prepared', (SELECT coalesce(json_agg(json_build_object(
      'gid', gid, 'database', database, 'owner', owner, 'xid_age', age(transaction),
      'open_seconds', greatest(0, extract(epoch FROM clock_timestamp() - prepared))::bigint)), '[]')
    FROM pg_prepared_xacts),
  'slots', (SELECT coalesce(json_agg(json_build_object(
      'name', slot_name, 'type', slot_type, 'active', active, 'database', database,
      'xmin_age', age(xmin), 'catalog_xmin_age', age(catalog_xmin), 'wal_status', wal_status,
      'kept_wal', CASE WHEN NOT pg_is_in_recovery()
        THEN greatest(0, pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn))::bigint END)), '[]')
    FROM pg_replication_slots),
  'walsenders', (SELECT coalesce(json_agg(json_build_object(
      'pid', pid, 'app', application_name, 'xmin_age', age(backend_xmin))), '[]')
    FROM pg_stat_replication WHERE backend_xmin IS NOT NULL),
  'tables', (SELECT coalesce(json_agg(json_build_object(
      'name', name, 'live', live, 'dead', dead, 'bytes', bytes)), '[]') FROM (
      SELECT schemaname || '.' || relname AS name, n_live_tup AS live, n_dead_tup AS dead,
             pg_relation_size(relid) AS bytes
      FROM pg_stat_user_tables WHERE n_dead_tup > 0 ORDER BY n_dead_tup DESC LIMIT 5) x)
)
FROM (SELECT pg_snapshot_xmax(pg_current_snapshot()) AS top) t;
