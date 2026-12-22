import type { DatabaseSync } from "node:sqlite";
import { ASSETS, EDGES, LAST_DAY, type Asset } from "./warehouse.js";

export type Anomaly = { table: string; kind: "volume" | "schema_drift" | "null_rate"; observed: string; expected: string };

type Run = { day: string; row_count: number; source_columns: string; null_rate: number };

export const median = (xs: number[]) => {
  const s = [...xs].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2;
};

export function detect(db: DatabaseSync, table: string): Anomaly[] {
  const runs = db.prepare("SELECT day, row_count, source_columns, null_rate FROM load_runs WHERE target = ? ORDER BY day, id").all(table) as unknown as Run[];
  const byDay = new Map(runs.map((r) => [r.day, r]));
  const latest = byDay.get(LAST_DAY);
  const history = [...byDay.values()].filter((r) => r.day !== LAST_DAY);
  if (!latest || history.length < 7) return [];
  const out: Anomaly[] = [];
  const base = median(history.map((r) => r.row_count));
  if (Math.abs(latest.row_count - base) / base > 0.3)
    out.push({ table, kind: "volume", observed: `${latest.row_count} rows`, expected: `about ${base} rows (14-day median)` });
  const before = history.at(-1)!.source_columns;
  if (latest.source_columns !== before) {
    const a = before.split(",");
    const b = latest.source_columns.split(",");
    out.push({
      table,
      kind: "schema_drift",
      observed: `new: ${b.filter((c) => !a.includes(c)).join(", ") || "none"}; missing: ${a.filter((c) => !b.includes(c)).join(", ") || "none"}`,
      expected: before,
    });
  }
  const nullBase = median(history.map((r) => r.null_rate));
  if (latest.null_rate - nullBase > 0.05)
    out.push({ table, kind: "null_rate", observed: `${Math.round(latest.null_rate * 100)}% null`, expected: `${Math.round(nullBase * 100)}% null` });
  return out;
}

export type Impacted = Asset & { depth: number };

export function downstream(db: DatabaseSync, start: string): Impacted[] {
  const values = EDGES.map(() => "(?,?)").join(",");
  const rows = db
    .prepare(
      `WITH RECURSIVE edges(src, dst) AS (VALUES ${values}),
       walk(node, depth) AS (SELECT ?, 0 UNION SELECT e.dst, w.depth + 1 FROM walk w JOIN edges e ON e.src = w.node)
       SELECT node, MIN(depth) AS depth FROM walk WHERE depth > 0 GROUP BY node ORDER BY depth, node`,
    )
    .all(...EDGES.flatMap((e) => [e.from, e.to]), start) as unknown as { node: string; depth: number }[];
  return rows.map((r) => ({ ...ASSETS.find((a) => a.name === r.node)!, depth: r.depth }));
}
