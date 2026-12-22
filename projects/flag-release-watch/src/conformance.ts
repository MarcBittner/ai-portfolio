import { dialect, type Dialect } from "./dialects";
import { healthSql, p95Sql, seriesSql } from "./queries";
import { Warehouse, type Event } from "./warehouse";
import type { Check, Variation } from "./types";

/** Three users with the flag (one hits two errors), twenty latency samples, one event outside the window. */
export function fixture(): Event[] {
  const e = (ts: number, user_id: string, variation: Variation, name: Event["name"], value = 1): Event => ({
    ts, user_id, flag_key: "fixture", variation, name, value,
  });
  return [
    e(1000, "a", "on", "exposure"),
    e(1001, "a", "on", "error"),
    e(1002, "a", "on", "error"),
    e(1003, "b", "on", "exposure"),
    e(1004, "b", "on", "feature_used"),
    e(1999, "c", "on", "exposure"),
    e(2000, "d", "off", "exposure"),
    e(2001, "d", "off", "purchase"),
    e(500, "old", "off", "error"),
    ...Array.from({ length: 20 }, (_, i) => e(1500, "a", "on", "latency_ms", (i + 1) * 10)),
  ];
}

export type Run = (sql: string) => Promise<Record<string, unknown>[]>;

export async function conformance(d: Dialect, run: Run): Promise<Check[]> {
  const health = await run(healthSql(d, "fixture", 1000));
  const p95 = await run(p95Sql(d, "fixture", 1000));
  const series = await run(seriesSql(d, "fixture", 1000, 1000));
  const on = health.find((r) => r.variation === "on") ?? {};
  const off = health.find((r) => r.variation === "off") ?? {};
  const check = (name: string, quirk: string, got: unknown, want: unknown): Check => ({
    name, quirk, got: String(got), want: String(want), passed: String(got) === String(want),
  });
  return [
    check("A user with two errors counts once", "count users, not rows", on.errored, 1),
    check("One in three is 0.333, not 0", "integer division", Number(on.error_rate).toFixed(3), "0.333"),
    check("Events before the window are ignored", "time filter", off.errored, 0),
    check("Used, bought and seen are counted per variation", "conditional counts", `${on.users}/${on.used}/${off.buyers}`, "3/1/1"),
    check("95th percentile of 10..200 is 190", "percentile functions", Number(p95.find((r) => r.variation === "on")?.p95), 190),
    check("1999 ms falls in the first one-second bucket", "bucket rounding", series.filter((r) => r.variation === "on").map((r) => Number(r.bucket)).join(","), "0"),
  ];
}

export function runHere(): Promise<Check[]> {
  const w = new Warehouse();
  w.ingest(fixture());
  return conformance(dialect("sqlite"), async (sql) => w.query(sql));
}
