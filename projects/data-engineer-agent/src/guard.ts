import type { DatabaseSync } from "node:sqlite";
import { PII_COLUMNS } from "./warehouse.js";

export const DRAFT_TABLES = ["raw_orders", "raw_customers", "stg_orders", "fct_revenue_daily", "dim_customers"];
const WRITE = /\b(insert|update|delete|drop|alter|create|attach|detach|pragma|replace|vacuum|reindex|load_extension|recursive)\b/i;

export function checkSql(db: DatabaseSync, sql: string): { ok: true; sql: string; rows: number } | { ok: false; reason: string } {
  const s = sql.trim().replace(/;\s*$/, "");
  const bare = s.replace(/'(?:[^']|'')*'/g, "''").replace(/["`\[\]]/g, " ");
  const no = (reason: string) => ({ ok: false as const, reason });
  if (s.length > 1200) return no("query too long");
  if (/--|\/\*|;/.test(bare)) return no("comments and multiple statements are not allowed");
  if (!/^select\b/i.test(bare)) return no("only a single SELECT is allowed");
  const w = WRITE.exec(bare);
  if (w) return no(`keyword ${w[1]!.toUpperCase()} is not allowed`);
  if (/(\bselect|\bdistinct|\ball|,|\.)\s*\*/i.test(bare.replace(/count\s*\(\s*\*\s*\)/gi, "count()"))) return no("SELECT * could expose personal data; name the columns");
  const words = new Set((bare.toLowerCase().match(/[a-z_][a-z0-9_]*/g) ?? []));
  const pii = PII_COLUMNS.find((c) => words.has(c));
  if (pii) return no(`column ${pii} holds personal data and agents may not select it`);
  const real = (db.prepare("SELECT name FROM sqlite_master").all() as { name: string }[]).map((r) => r.name.toLowerCase());
  const bad = [...words].find((x) => x.startsWith("sqlite_") || x.startsWith("pragma_") || (real.includes(x) && !DRAFT_TABLES.includes(x)));
  if (bad) return no(`table ${bad} is outside the agent's read scope`);
  // SQLite reads a string literal as a table name, so literals are checked too.
  const quoted = (s.match(/'(?:[^']|'')*'/g) ?? []).map((q) => q.slice(1, -1).toLowerCase()).find((q) => real.includes(q) || q.startsWith("sqlite_") || q.startsWith("pragma_"));
  if (quoted) return no(`table name ${quoted} may not be quoted as a string`);
  // The dry run is synchronous; bound the size of a join.
  if ([...bare.toLowerCase().matchAll(/\b[a-z_][a-z0-9_]*\b(?!\s*\.)/g)].filter((m) => real.includes(m[0])).length > 3) return no("too many table references in one query");
  try {
    const rows = (db.prepare(`SELECT COUNT(*) AS n FROM (${s} LIMIT 5000)`).get() as { n: number }).n;
    return rows ? { ok: true, sql: s, rows } : no("dry run returned no rows");
  } catch (e) {
    return no(`dry run failed: ${(e as Error).message}`);
  }
}
