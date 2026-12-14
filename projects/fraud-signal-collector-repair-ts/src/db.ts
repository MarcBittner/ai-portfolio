import { PGlite } from "@electric-sql/pglite";

export type Db = PGlite;

const SCHEMA = `
create table source_state (
  sid text not null,
  source text not null,
  ver int not null,
  spec jsonb not null,
  spec_n int not null,
  status text not null,
  last_good jsonb not null,
  held jsonb not null,
  proposal jsonb,
  failures jsonb not null,
  primary key (sid, source)
);
create table signals (sid text not null, source text not null, batch int not null, spec_n int not null, row jsonb not null);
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
  return db;
}

export async function dropSession(db: Db, sid: string): Promise<void> {
  for (const t of ["source_state", "signals", "audit_log"]) await db.query(`delete from ${t} where sid = $1`, [sid]);
}
