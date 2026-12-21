import type { Db } from "./db.ts";

export interface Search {
  facility?: number;
  minSqft?: number;
  maxRentCents?: number;
  climate?: boolean;
  after?: number;
  limit: number;
}

export interface UnitRow {
  id: number;
  facility_id: number;
  label: string;
  size_sqft: number;
  climate: number;
  rent_cents: number;
}

export function searchSql(s: Search): { sql: string; args: (number | string)[] } {
  const where = ["status = 'available'", "id > ?"];
  const args: (number | string)[] = [s.after ?? 0];
  if (s.facility !== undefined) { where.push("facility_id = ?"); args.push(s.facility); }
  if (s.minSqft !== undefined) { where.push("size_sqft >= ?"); args.push(s.minSqft); }
  if (s.maxRentCents !== undefined) { where.push("rent_cents <= ?"); args.push(s.maxRentCents); }
  if (s.climate !== undefined) { where.push("climate = ?"); args.push(s.climate ? 1 : 0); }
  args.push(s.limit + 1);
  return { sql: `SELECT id, facility_id, label, size_sqft, climate, rent_cents FROM units WHERE ${where.join(" AND ")} ORDER BY id LIMIT ?`, args };
}

export function searchUnits(db: Db, s: Search) {
  const { sql, args } = searchSql(s);
  const t0 = performance.now();
  const rows = db.prepare(sql).all(...args) as unknown as UnitRow[];
  const ms = performance.now() - t0;
  const plan = (db.prepare("EXPLAIN QUERY PLAN " + sql).all(...args) as { detail: string }[]).map((p) => p.detail);
  const more = rows.length > s.limit;
  const page = more ? rows.slice(0, s.limit) : rows;
  return { units: page, next: more ? page[page.length - 1].id : null, ms: round(ms), plan, sql };
}

export function occupancy(db: Db) {
  const t0 = performance.now();
  const rows = db
    .prepare(
      `SELECT f.id, f.name, f.city, COUNT(*) AS units, SUM(u.status = 'occupied') AS occupied,
              SUM(CASE WHEN u.status = 'occupied' THEN u.rent_cents ELSE 0 END) AS monthly_rent_cents
       FROM facilities f JOIN units u ON u.facility_id = f.id GROUP BY f.id ORDER BY f.id`,
    )
    .all();
  return { facilities: rows, ms: round(performance.now() - t0) };
}

export type ReserveResult = { ok: true; leaseId: number } | { ok: false; code: "unit_taken" | "no_such_unit" };

export function reserve(db: Db, unitId: number, tenantName: string, today: string): ReserveResult {
  db.exec("BEGIN IMMEDIATE");
  try {
    const exists = db.prepare("SELECT 1 AS x FROM units WHERE id = ?").get(unitId);
    if (!exists) { db.exec("ROLLBACK"); return { ok: false, code: "no_such_unit" }; }
    const taken = db.prepare("UPDATE units SET status = 'occupied' WHERE id = ? AND status = 'available'").run(unitId);
    if (taken.changes === 0) { db.exec("ROLLBACK"); return { ok: false, code: "unit_taken" }; }
    const t = db.prepare("INSERT INTO tenants(name) VALUES (?)").run(tenantName);
    const l = db.prepare("INSERT INTO leases(unit_id, tenant_id, start_date, status) VALUES (?,?,?, 'active')").run(unitId, t.lastInsertRowid, today);
    db.exec("COMMIT");
    return { ok: true, leaseId: Number(l.lastInsertRowid) };
  } catch (e) {
    db.exec("ROLLBACK");
    throw e;
  }
}

export function round(n: number): number {
  return Math.round(n * 100) / 100;
}
