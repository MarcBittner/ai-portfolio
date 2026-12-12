import { PGlite } from "@electric-sql/pglite";
import { CARRIER_FEED, LINES, TERMINAL_FEED } from "./data.ts";

export type Db = PGlite;

const SCHEMA = `
create table invoice_lines (
  seq int primary key,
  line text not null unique,
  container text not null,
  charge text not null,
  from_day text not null,
  to_day text not null,
  rate int not null
);
create table terminal_feed (id serial primary key, container text not null, code text not null, ts text not null);
create table carrier_feed (id serial primary key, container text not null, name text not null, day text not null);
create table exceptions (id serial primary key, sid text not null, from_day text not null, to_day text not null);
create table audit_log (
  sid text not null,
  n int not null,
  who text not null,
  action text not null,
  detail text not null,
  prev text not null,
  hash text not null,
  primary key (sid, n)
);
`;

export async function openDb(): Promise<Db> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  for (const [i, l] of LINES.entries()) {
    await db.query("insert into invoice_lines values ($1,$2,$3,$4,$5,$6,$7)", [i, l.line, l.container, l.charge, l.from, l.to, l.rate]);
  }
  for (const r of TERMINAL_FEED) await db.query("insert into terminal_feed (container, code, ts) values ($1,$2,$3)", r);
  for (const r of CARRIER_FEED) await db.query("insert into carrier_feed (container, name, day) values ($1,$2,$3)", r);
  return db;
}

export async function dropSession(db: Db, sid: string): Promise<void> {
  await db.query("delete from exceptions where sid = $1", [sid]);
  await db.query("delete from audit_log where sid = $1", [sid]);
}
