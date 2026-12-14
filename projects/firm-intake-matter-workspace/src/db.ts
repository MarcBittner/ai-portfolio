/* eslint-disable @typescript-eslint/no-explicit-any */
export interface Stmt {
  run(...a: any[]): { changes: number | bigint };
  get(...a: any[]): any;
  all(...a: any[]): any[];
}
export interface Db {
  exec(sql: string): void;
  prepare(sql: string): Stmt;
}

export function openDb(): Db {
  const { DatabaseSync } = require("node:sqlite") as { DatabaseSync: new (p: string) => Db };
  const db = new DatabaseSync(":memory:");
  db.exec(`
    CREATE TABLE tenants (id TEXT PRIMARY KEY, name TEXT NOT NULL);
    CREATE TABLE users (id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id), name TEXT NOT NULL, role TEXT NOT NULL, token TEXT NOT NULL UNIQUE);
    CREATE TABLE clients (id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id), name TEXT NOT NULL);
    CREATE TABLE matters (id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id), client_id TEXT NOT NULL REFERENCES clients(id),
      title TEXT NOT NULL, type TEXT NOT NULL, adverse TEXT NOT NULL, status TEXT NOT NULL, deadline TEXT, opened_by TEXT NOT NULL);
    CREATE TABLE intakes (id INTEGER PRIMARY KEY AUTOINCREMENT, tenant_id TEXT NOT NULL REFERENCES tenants(id), text TEXT NOT NULL,
      extracted TEXT NOT NULL, conflicts TEXT NOT NULL, deadline TEXT, draft TEXT NOT NULL, status TEXT NOT NULL, engine TEXT NOT NULL,
      created_by TEXT NOT NULL, matter_id TEXT);
    CREATE TABLE audit (id INTEGER PRIMARY KEY AUTOINCREMENT, tenant_id TEXT NOT NULL REFERENCES tenants(id), user_name TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL, at TEXT NOT NULL);
    CREATE INDEX matters_tenant ON matters(tenant_id);
    CREATE INDEX intakes_tenant ON intakes(tenant_id);
  `);
  return db;
}

export function seed(db: Db): void {
  const t = db.prepare("INSERT INTO tenants VALUES (?, ?)");
  t.run("t-harbor", "Harbor & Vale LLP");
  t.run("t-ridgeline", "Ridgeline Counsel");
  const u = db.prepare("INSERT INTO users VALUES (?, ?, ?, ?, ?)");
  u.run("u1", "t-harbor", "Priya Nair", "partner", "demo-harbor-partner");
  u.run("u2", "t-harbor", "Sam Ortega", "paralegal", "demo-harbor-paralegal");
  u.run("u3", "t-ridgeline", "Elena Voss", "partner", "demo-ridgeline-partner");
  const c = db.prepare("INSERT INTO clients VALUES (?, ?, ?)");
  c.run("c1", "t-harbor", "Northgate Dental Group");
  c.run("c2", "t-harbor", "Maria Okafor");
  c.run("c3", "t-harbor", "Desmond Pryce");
  c.run("c4", "t-ridgeline", "Cedar Ridge Properties LLC");
  c.run("c5", "t-ridgeline", "Lumen Freight Inc.");
  const m = db.prepare("INSERT INTO matters VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");
  m.run("M-1001", "t-harbor", "c1", "Northgate Dental v. Brightline Supply", "Contract dispute", "Brightline Supply LLC", "open", "2029-02-10", "Priya Nair");
  m.run("M-1002", "t-harbor", "c2", "Okafor employment claim", "Employment", "Lumen Freight Inc.", "open", "2026-12-31", "Priya Nair");
  m.run("M-1003", "t-harbor", "c3", "Pryce premises injury", "Personal injury", "Cedar Ridge Properties LLC", "open", "2027-03-14", "Priya Nair");
  m.run("M-2201", "t-ridgeline", "c4", "Cedar Ridge eviction, unit 4B", "Landlord-tenant", "Tomas Reyes", "open", "2027-01-20", "Elena Voss");
  m.run("M-2202", "t-ridgeline", "c5", "Lumen Freight wage defense", "Employment", "Janelle Ford", "open", "2027-05-02", "Elena Voss");
}
