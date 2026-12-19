import { Database } from "bun:sqlite";
import { drizzle } from "drizzle-orm/bun-sqlite";
import { sqliteTable, text, integer } from "drizzle-orm/sqlite-core";
import { SITES, type Row } from "./model.ts";

export const sitesT = sqliteTable("sites", { id: integer("id").primaryKey(), key: text("key").notNull(), name: text("name").notNull(), domain: text("domain").notNull() });
export const flagsT = sqliteTable("flags", { key: text("key").primaryKey(), on: integer("on").notNull(), excludeDevices: text("exclude_devices").notNull(), note: text("note").notNull() });
export const deploysT = sqliteTable("deploys", { id: integer("id").primaryKey({ autoIncrement: true }), ts: integer("ts").notNull(), release: text("release").notNull(), note: text("note").notNull() });

export const sqlite = new Database(":memory:");
export const orm = drizzle(sqlite);

// Warehouse side: the sort key (site, ts, id) plays the role of ClickHouse ORDER BY. WITHOUT ROWID stores rows in that order.
sqlite.exec(`
CREATE TABLE sites (id INTEGER PRIMARY KEY, key TEXT NOT NULL, name TEXT NOT NULL, domain TEXT NOT NULL);
CREATE TABLE flags (key TEXT PRIMARY KEY, "on" INTEGER NOT NULL, exclude_devices TEXT NOT NULL, note TEXT NOT NULL);
CREATE TABLE deploys (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, release TEXT NOT NULL, note TEXT NOT NULL);
CREATE TABLE events (
  id TEXT NOT NULL, site INTEGER NOT NULL, ts INTEGER NOT NULL, type TEXT NOT NULL, path TEXT NOT NULL, ref TEXT NOT NULL,
  country TEXT NOT NULL, device TEXT NOT NULL, release TEXT NOT NULL, vid TEXT NOT NULL, s INTEGER NOT NULL, msg TEXT,
  PRIMARY KEY (site, ts, id)
) WITHOUT ROWID;
CREATE TABLE r_total (site INTEGER, hour INTEGER, type TEXT, n INTEGER, s INTEGER, PRIMARY KEY (site, hour, type)) WITHOUT ROWID;
CREATE TABLE r_country (site INTEGER, hour INTEGER, type TEXT, country TEXT, n INTEGER, s INTEGER, PRIMARY KEY (site, hour, type, country)) WITHOUT ROWID;
CREATE TABLE r_ref (site INTEGER, hour INTEGER, type TEXT, ref TEXT, n INTEGER, s INTEGER, PRIMARY KEY (site, hour, type, ref)) WITHOUT ROWID;
CREATE TABLE r_dev_rel (site INTEGER, hour INTEGER, type TEXT, device TEXT, release TEXT, n INTEGER, s INTEGER, PRIMARY KEY (site, hour, type, device, release)) WITHOUT ROWID;
`);
for (const s of SITES) orm.insert(sitesT).values(s).run();

const insEvent = sqlite.prepare("INSERT OR IGNORE INTO events (id,site,ts,type,path,ref,country,device,release,vid,s,msg) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)");
const upTotal = sqlite.prepare("INSERT INTO r_total VALUES (?,?,?,?,?) ON CONFLICT DO UPDATE SET n=n+excluded.n, s=s+excluded.s");
const upCountry = sqlite.prepare("INSERT INTO r_country VALUES (?,?,?,?,?,?) ON CONFLICT DO UPDATE SET n=n+excluded.n, s=s+excluded.s");
const upRef = sqlite.prepare("INSERT INTO r_ref VALUES (?,?,?,?,?,?) ON CONFLICT DO UPDATE SET n=n+excluded.n, s=s+excluded.s");
const upDevRel = sqlite.prepare("INSERT INTO r_dev_rel VALUES (?,?,?,?,?,?,?) ON CONFLICT DO UPDATE SET n=n+excluded.n, s=s+excluded.s");

type Agg = Map<string, { a: (string | number)[]; n: number; s: number }>;
function bump(m: Agg, key: string, a: (string | number)[], s: number) {
  const e = m.get(key);
  if (e) { e.n++; e.s += s; } else m.set(key, { a, n: 1, s });
}

/** One transaction per batch: raw rows plus every rollup, like an insert into a table with materialized views. */
export const writeBatch = sqlite.transaction((rows: Row[]): number => {
  const tot: Agg = new Map(), cty: Agg = new Map(), ref: Agg = new Map(), dr: Agg = new Map();
  let inserted = 0;
  for (const r of rows) {
    const res = insEvent.run(r.id, r.site, r.ts, r.type, r.path, r.ref, r.country, r.device, r.release, r.vid, r.s, r.msg);
    if (!res.changes) continue;
    inserted++;
    const h = r.ts - (r.ts % 3600);
    bump(tot, `${r.site}|${h}|${r.type}`, [r.site, h, r.type], r.s);
    bump(cty, `${r.site}|${h}|${r.type}|${r.country}`, [r.site, h, r.type, r.country], r.s);
    bump(ref, `${r.site}|${h}|${r.type}|${r.ref}`, [r.site, h, r.type, r.ref], r.s);
    bump(dr, `${r.site}|${h}|${r.type}|${r.device}|${r.release}`, [r.site, h, r.type, r.device, r.release], r.s);
  }
  for (const e of tot.values()) upTotal.run(...e.a, e.n, e.s);
  for (const e of cty.values()) upCountry.run(...e.a, e.n, e.s);
  for (const e of ref.values()) upRef.run(...e.a, e.n, e.s);
  for (const e of dr.values()) upDevRel.run(...e.a, e.n, e.s);
  return inserted;
});

export function dropAfter(ts: number) {
  const h = ts - (ts % 3600);
  sqlite.transaction(() => {
    sqlite.run("DELETE FROM events WHERE site=1 AND ts>=?", [ts]);
    for (const t of ["r_total", "r_country", "r_ref", "r_dev_rel"]) sqlite.run(`DELETE FROM ${t} WHERE site=1 AND hour>=?`, [h]);
    sqlite.run("DELETE FROM events WHERE site=2");
    for (const t of ["r_total", "r_country", "r_ref", "r_dev_rel"]) sqlite.run(`DELETE FROM ${t} WHERE site=2`);
  })();
}
