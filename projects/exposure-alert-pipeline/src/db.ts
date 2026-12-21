import { DatabaseSync } from "node:sqlite";

export const MIGRATIONS: { version: number; sql: string }[] = [
  {
    version: 1,
    sql: `CREATE TABLE events (
      id INTEGER PRIMARY KEY, idem_key TEXT NOT NULL UNIQUE, body_hash TEXT NOT NULL, member_id TEXT NOT NULL,
      kind TEXT NOT NULL, masked_value TEXT NOT NULL, fingerprint TEXT NOT NULL, source TEXT NOT NULL,
      flags TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, next_at INTEGER NOT NULL,
      last_error TEXT, created_at INTEGER NOT NULL);
    CREATE TABLE cases (
      id INTEGER PRIMARY KEY, member_id TEXT NOT NULL, kind TEXT NOT NULL, fingerprint TEXT NOT NULL,
      masked_value TEXT NOT NULL, score INTEGER NOT NULL, severity TEXT NOT NULL, route TEXT NOT NULL,
      reasons TEXT NOT NULL, sightings INTEGER NOT NULL DEFAULT 1, created_at INTEGER NOT NULL,
      UNIQUE (member_id, kind, fingerprint));`,
  },
  {
    version: 2,
    sql: `CREATE INDEX events_due ON events (status, next_at);
    CREATE INDEX cases_member ON cases (member_id, severity);
    CREATE TABLE audit (id INTEGER PRIMARY KEY, at INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, subject TEXT NOT NULL);`,
  },
];

export function openDb(path = ":memory:"): DatabaseSync {
  const db = new DatabaseSync(path);
  db.exec("PRAGMA foreign_keys = ON; CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)");
  const row = db.prepare("SELECT MAX(version) AS v FROM schema_version").get() as { v: number | null };
  let current = row.v ?? 0;
  for (const m of MIGRATIONS.filter((x) => x.version > current)) {
    db.exec("BEGIN");
    try {
      db.exec(m.sql);
      db.prepare("INSERT INTO schema_version (version) VALUES (?)").run(m.version);
      db.exec("COMMIT");
      current = m.version;
    } catch (e) {
      db.exec("ROLLBACK");
      throw e;
    }
  }
  return db;
}

export function schemaVersion(db: DatabaseSync): number {
  return ((db.prepare("SELECT MAX(version) AS v FROM schema_version").get() as { v: number }).v);
}
