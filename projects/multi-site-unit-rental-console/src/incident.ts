import { FIX_INDEX, TODAY } from "./db.ts";
import type { Db } from "./db.ts";
import { round } from "./units.ts";

export type Variant = "per_lease" | "joined";

export interface Delinquent {
  lease_id: number;
  unit_label: string;
  last_paid: string | null;
  days_late: number;
}

const GRACE_DAYS = 30;

function daysLate(last: string | null, startDate: string): number {
  const from = last ?? startDate;
  return Math.floor((Date.parse(TODAY) - Date.parse(from)) / 86_400_000);
}

export function hasIndex(db: Db): boolean {
  return db.prepare("SELECT 1 AS x FROM sqlite_master WHERE name = 'idx_payments_lease'").get() !== undefined;
}

export function setIndex(db: Db, on: boolean): boolean {
  if (on && !hasIndex(db)) db.exec(FIX_INDEX);
  if (!on && hasIndex(db)) db.exec("DROP INDEX idx_payments_lease");
  return hasIndex(db);
}

const ACTIVE = "SELECT l.id, l.start_date, u.label FROM units u JOIN leases l ON l.unit_id = u.id AND l.status = 'active' WHERE u.facility_id = ? ORDER BY l.id";
const LAST_PAID = "SELECT MAX(paid_on) AS last FROM payments WHERE lease_id = ?";
const JOINED = `SELECT l.id, l.start_date, u.label, MAX(p.paid_on) AS last
  FROM units u JOIN leases l ON l.unit_id = u.id AND l.status = 'active' LEFT JOIN payments p ON p.lease_id = l.id
  WHERE u.facility_id = ? GROUP BY l.id ORDER BY l.id`;

export function delinquent(db: Db, facility: number, variant: Variant) {
  const t0 = performance.now();
  let queries = 1;
  const out: Delinquent[] = [];
  if (variant === "per_lease") {
    const leases = db.prepare(ACTIVE).all(facility) as { id: number; start_date: string; label: string }[];
    const last = db.prepare(LAST_PAID);
    for (const l of leases) {
      queries++;
      const row = last.get(l.id) as { last: string | null };
      const d = daysLate(row.last, l.start_date);
      if (d > GRACE_DAYS) out.push({ lease_id: l.id, unit_label: l.label, last_paid: row.last, days_late: d });
    }
  } else {
    const rows = db.prepare(JOINED).all(facility) as { id: number; start_date: string; label: string; last: string | null }[];
    for (const l of rows) {
      const d = daysLate(l.last, l.start_date);
      if (d > GRACE_DAYS) out.push({ lease_id: l.id, unit_label: l.label, last_paid: l.last, days_late: d });
    }
  }
  const ms = round(performance.now() - t0);
  const sql = variant === "per_lease" ? LAST_PAID : JOINED;
  const arg = variant === "per_lease" ? 1 : facility;
  const plan = (db.prepare("EXPLAIN QUERY PLAN " + sql).all(arg) as { detail: string }[]).map((p) => p.detail);
  return { variant, facility, indexed: hasIndex(db), queries, ms, roundTripMs: round(ms + queries), count: out.length, rows: out.slice(0, 8), plan };
}
