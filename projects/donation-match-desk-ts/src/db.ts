import { DatabaseSync } from "node:sqlite";

type SQLInputValue = null | number | bigint | string;
import { readFileSync } from "node:fs";
import { charityRows, donationRows } from "./seed.ts";

const numbered = (sql: string) => sql.replace(/\$(\d+)/g, "?$1");

export class Db {
  raw: DatabaseSync;
  constructor() {
    this.raw = new DatabaseSync(":memory:");
    this.raw.exec("PRAGMA foreign_keys = ON");
  }
  async query<T = Record<string, any>>(sql: string, params: unknown[] = []): Promise<{ rows: T[] }> {
    return { rows: this.raw.prepare(numbered(sql)).all(...(params as SQLInputValue[])) as T[] };
  }
  async run(sql: string, params: unknown[] = []): Promise<{ id: number }> {
    const r = this.raw.prepare(numbered(sql)).run(...(params as SQLInputValue[]));
    return { id: Number(r.lastInsertRowid) };
  }
  async close() {
    this.raw.close();
  }
}

export async function openDb(opts: { charities?: number; asOf?: Date } = {}): Promise<Db> {
  const db = new Db();
  db.raw.exec(readFileSync(new URL("./schema.sql", import.meta.url), "utf8"));
  const asOf = opts.asOf ?? new Date();
  db.raw.exec("BEGIN");
  const ch = db.raw.prepare("INSERT INTO charities VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)");
  const cat = db.raw.prepare("INSERT INTO charity_categories VALUES (?, ?)");
  for (const c of charityRows(opts.charities ?? 4000, asOf)) {
    ch.run(c.id, c.name, c.city, c.state, c.lat, c.lon, c.cold_storage ? 1 : 0, c.weekly_capacity_lbs, c.tax_status, c.verified_until, c.people_served);
    for (const k of c.categories) cat.run(c.id, k);
  }
  const dn = db.raw.prepare("INSERT INTO donations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)");
  for (const d of donationRows(asOf)) dn.run(d.id, d.brand, d.product, d.category, d.lbs, d.value_per_lb, d.cold_chain ? 1 : 0, d.origin_city, d.lat, d.lon, d.expires_on);
  db.raw.exec("COMMIT");
  return db;
}
