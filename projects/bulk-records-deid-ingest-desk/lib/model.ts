import type { CleanRow } from "./deid";

export const DDL = `create table dataset_run (
  id        int primary key,
  rows_in   bigint not null,
  released  boolean not null default false
);
create table clean_record (
  run_id     int    not null references dataset_run(id),
  record_id  text   not null,
  subject    text   not null,          -- keyed token, never the email
  dob_year   smallint not null,        -- generalized from full date
  zip3       char(3) not null,         -- generalized from zip5
  category   text   not null,
  amount     numeric(12,2) not null,
  note       text   not null,          -- scrubbed free text
  primary key (run_id, record_id)      -- the idempotency key
);
create index clean_by_category_amount on clean_record (run_id, category, amount);
create table chunk_manifest (
  run_id int, chunk int, rows int, stored int, quarantined int, sha256 char(64),
  primary key (run_id, chunk)
);
create table quarantine (run_id int, record_id text, reason text);
create table audit_log (seq bigint primary key, actor text, action text, detail text, prev char(64), hash char(64));`;

export const MIGRATION = [
  "Expand: add nullable column `consent_basis` (metadata-only, no table rewrite).",
  "Backfill in 5,000-row batches keyed by (run_id, record_id); each batch is its own transaction.",
  "Dual-write for one release; read from the new column behind a flag.",
  "Contract: set NOT NULL after a constraint is added `not valid` then validated, so no long lock.",
];

export type Timing = { query: string; matches: number; scanRowsExamined: number; indexRowsExamined: number; scanMs: number; indexMs: number; speedup: number };

export function indexVsScan(rows: CleanRow[], category: string, minAmount: number, reps = 40): Timing {
  const t0 = performance.now();
  let matches = 0;
  for (let k = 0; k < reps; k++) {
    matches = 0;
    for (const r of rows) if (r.category === category && r.amount >= minAmount) matches++;
  }
  const scanMs = (performance.now() - t0) / reps;

  const byCat = new Map<string, CleanRow[]>();
  for (const r of rows) {
    const a = byCat.get(r.category) ?? [];
    a.push(r);
    byCat.set(r.category, a);
  }
  for (const a of byCat.values()) a.sort((x, y) => x.amount - y.amount);

  const t1 = performance.now();
  let m2 = 0, examined = 0;
  for (let k = 0; k < reps; k++) {
    const a = byCat.get(category) ?? [];
    let lo = 0, hi = a.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (a[mid].amount < minAmount) lo = mid + 1;
      else hi = mid;
    }
    m2 = a.length - lo;
    examined = Math.ceil(Math.log2(a.length + 1)) + m2;
  }
  const indexMs = (performance.now() - t1) / reps;
  return {
    query: `select count(*) from clean_record where run_id=$1 and category='${category}' and amount >= ${minAmount}`,
    matches: m2 === matches ? matches : -1,
    scanRowsExamined: rows.length,
    indexRowsExamined: examined,
    scanMs: Math.round(scanMs * 1000) / 1000,
    indexMs: Math.round(indexMs * 1000) / 1000,
    speedup: Math.round(scanMs / Math.max(indexMs, 0.0005)),
  };
}
