import { DatabaseSync } from "node:sqlite";

export type Db = DatabaseSync;

export const TODAY = "2026-12-01";
const SIZES = [25, 50, 75, 100, 150, 200, 300];
const CITIES = ["Phoenix AZ", "Tampa FL", "Denver CO", "Columbus OH", "Austin TX", "Raleigh NC", "Boise ID", "Reno NV"];

export const SCHEMA = `
CREATE TABLE facilities (id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL);
CREATE TABLE units (
  id INTEGER PRIMARY KEY, facility_id INTEGER NOT NULL REFERENCES facilities(id), label TEXT NOT NULL,
  size_sqft INTEGER NOT NULL, climate INTEGER NOT NULL CHECK (climate IN (0,1)), rent_cents INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('available','occupied')));
CREATE TABLE tenants (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE leases (
  id INTEGER PRIMARY KEY, unit_id INTEGER NOT NULL REFERENCES units(id), tenant_id INTEGER NOT NULL REFERENCES tenants(id),
  start_date TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('active','ended')));
CREATE TABLE payments (id INTEGER PRIMARY KEY, lease_id INTEGER NOT NULL REFERENCES leases(id), paid_on TEXT NOT NULL, amount_cents INTEGER NOT NULL);
CREATE TABLE sprint_items (id INTEGER PRIMARY KEY, title TEXT NOT NULL, points INTEGER NOT NULL, status TEXT NOT NULL CHECK (status IN ('todo','doing','done')), done_day INTEGER);
CREATE INDEX idx_units_search ON units(status, facility_id, size_sqft, id);
CREATE UNIQUE INDEX idx_one_active_lease ON leases(unit_id) WHERE status = 'active';
CREATE INDEX idx_units_facility ON units(facility_id);
CREATE INDEX idx_leases_unit ON leases(unit_id, status);
`;

export const FIX_INDEX = "CREATE INDEX idx_payments_lease ON payments(lease_id, paid_on)";

function rng(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function daysBefore(day: string, n: number): string {
  return new Date(Date.parse(day) - n * 86_400_000).toISOString().slice(0, 10);
}

export interface SeedSize {
  facilities: number;
  unitsPer: number;
}

export function openDb(size: SeedSize = { facilities: 24, unitsPer: 1000 }): Db {
  const db = new DatabaseSync(":memory:");
  db.exec(SCHEMA);
  const r = rng(7);
  const fac = db.prepare("INSERT INTO facilities VALUES (?,?,?)");
  const unit = db.prepare("INSERT INTO units VALUES (?,?,?,?,?,?,?)");
  const tenant = db.prepare("INSERT INTO tenants VALUES (?,?)");
  const lease = db.prepare("INSERT INTO leases VALUES (?,?,?,?,?)");
  const pay = db.prepare("INSERT INTO payments VALUES (?,?,?,?)");
  db.exec("BEGIN");
  let unitId = 0;
  let leaseId = 0;
  let payId = 0;
  for (let f = 1; f <= size.facilities; f++) {
    fac.run(f, `Site ${String(f).padStart(2, "0")}`, CITIES[f % CITIES.length]);
    for (let n = 1; n <= size.unitsPer; n++) {
      unitId++;
      const sq = SIZES[Math.floor(r() * SIZES.length)];
      const climate = r() < 0.35 ? 1 : 0;
      const rent = Math.round((sq * (0.9 + r() * 0.5) + climate * 18) * 100);
      const occupied = r() < 0.82;
      unit.run(unitId, f, `${String.fromCharCode(65 + (n % 8))}-${n}`, sq, climate, rent, occupied ? "occupied" : "available");
      if (!occupied) continue;
      leaseId++;
      tenant.run(leaseId, `Tenant ${leaseId}`);
      const age = 40 + Math.floor(r() * 400);
      lease.run(leaseId, unitId, leaseId, daysBefore(TODAY, age), "active");
      const late = r() < 0.07;
      const months = Math.min(Math.floor(age / 30), 3);
      for (let m = 0; m < months; m++) {
        const lag = (late ? 45 : 2) + m * 30;
        pay.run(++payId, leaseId, daysBefore(TODAY, lag), rent);
      }
    }
  }
  db.exec("COMMIT");
  db.exec(
    `INSERT INTO sprint_items(title, points, status, done_day) VALUES
     ('Unit search with keyset paging', 5, 'done', 2),
     ('Reserve-unit endpoint with conflict check', 3, 'done', 4),
     ('Delinquency report fix and index', 3, 'doing', NULL),
     ('Occupancy rollup per facility', 5, 'todo', NULL),
     ('Rent-roll CSV export', 2, 'todo', NULL),
     ('Lease-end reminder job', 3, 'todo', NULL)`,
  );
  return db;
}
