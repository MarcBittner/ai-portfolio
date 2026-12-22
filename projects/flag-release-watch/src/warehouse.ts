import { DatabaseSync } from "node:sqlite";
import { dialect } from "./dialects";
import { healthSql, p95Sql, seriesSql } from "./queries";
import type { Arm, Variation } from "./types";

export interface Event {
  ts: number;
  user_id: string;
  flag_key: string;
  variation: Variation;
  name: "exposure" | "feature_used" | "error" | "latency_ms" | "purchase";
  value: number;
}

export const SCHEMA = `CREATE TABLE events (
  ts BIGINT NOT NULL,
  user_id TEXT NOT NULL,
  flag_key TEXT NOT NULL,
  variation TEXT NOT NULL,
  name TEXT NOT NULL,
  value DOUBLE PRECISION NOT NULL
)`;

const sqlite = dialect("sqlite");
type Row = Record<string, unknown>;

export class Warehouse {
  private db = new DatabaseSync(":memory:");
  private insert;

  constructor() {
    this.db.exec(SCHEMA);
    this.db.exec("CREATE INDEX events_flag_ts ON events (flag_key, ts)");
    this.insert = this.db.prepare("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)");
  }

  ingest(events: Event[]): void {
    this.db.exec("BEGIN");
    for (const e of events) this.insert.run(e.ts, e.user_id, e.flag_key, e.variation, e.name, e.value);
    this.db.exec("COMMIT");
  }

  prune(beforeMs: number): void {
    this.db.prepare("DELETE FROM events WHERE ts < ?").run(beforeMs);
  }

  query(sql: string): Row[] {
    return this.db.prepare(sql).all().map((r) => ({ ...(r as Row) }));
  }

  arms(flag: string, sinceMs: number): Record<Variation, Arm> {
    const empty = (): Arm => ({ users: 0, used: 0, errored: 0, buyers: 0, p95: null });
    const arms: Record<Variation, Arm> = { on: empty(), off: empty() };
    for (const r of this.query(healthSql(sqlite, flag, sinceMs))) {
      Object.assign(arms[r.variation as Variation], {
        users: Number(r.users), used: Number(r.used), errored: Number(r.errored), buyers: Number(r.buyers),
      });
    }
    for (const r of this.query(p95Sql(sqlite, flag, sinceMs))) arms[r.variation as Variation].p95 = Number(r.p95);
    return arms;
  }

  series(flag: string, sinceMs: number, bucketMs: number, buckets: number): Record<Variation, (number | null)[]> {
    const out = { on: Array<number | null>(buckets).fill(null), off: Array<number | null>(buckets).fill(null) };
    for (const r of this.query(seriesSql(sqlite, flag, sinceMs, bucketMs))) {
      const i = Number(r.bucket);
      if (i >= 0 && i < buckets && r.error_rate !== null) out[r.variation as Variation][i] = Number(r.error_rate);
    }
    return out;
  }
}
