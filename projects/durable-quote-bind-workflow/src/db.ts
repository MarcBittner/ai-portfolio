import { PGlite } from "@electric-sql/pglite";

const SCHEMA = `
create table workflows (
  id serial primary key,
  idem_key text not null unique,
  input jsonb not null,
  status text not null default 'running',
  attempts int not null default 0,
  run_after int not null default 0,
  lease_until int,
  error text
);
create table journal (
  seq serial,
  wf_id int not null,
  step text not null,
  result jsonb not null,
  at int not null,
  primary key (wf_id, step)
);
create table bus (
  id serial primary key,
  topic text not null,
  payload jsonb not null,
  status text not null default 'ready',
  deliveries int not null default 0,
  run_after int not null default 0,
  error text
);
create table charges (
  id serial primary key,
  idem_key text unique,
  quote_ref text not null,
  amount_cents int not null,
  status text not null default 'captured'
);
create table policies (
  id serial primary key,
  idem_key text unique,
  quote_ref text not null,
  premium_cents int not null
);
create table certificates (
  id serial primary key,
  idem_key text unique,
  policy_id int not null
);
create table trace (
  seq serial primary key,
  at int not null,
  actor text not null,
  event text not null,
  detail text not null
);`;

export async function openDb(): Promise<PGlite> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  return db;
}

export async function resetDb(db: PGlite): Promise<void> {
  await db.exec("truncate workflows, journal, bus, charges, policies, certificates, trace restart identity");
}
