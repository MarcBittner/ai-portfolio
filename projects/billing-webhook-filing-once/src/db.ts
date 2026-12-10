import { PGlite } from "@electric-sql/pglite";

const SCHEMA = `
create table webhook_inbox (
  dedupe_key text primary key,
  event_id text not null,
  received_at int not null
);
create table filings (
  id serial primary key,
  dedupe_key text not null unique,
  merchant text not null,
  state text not null,
  period text not null,
  tax_cents int not null,
  tax_id text not null,
  status text not null default 'queued',
  attempts int not null default 0,
  run_after int not null default 0,
  lease_until int,
  last_error text,
  confirmation text,
  needs_amendment boolean not null default false
);
create table authority_returns (
  confirmation serial primary key,
  idempotency_key text unique,
  merchant text not null,
  state text not null,
  period text not null,
  tax_cents int not null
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
  await db.exec("truncate webhook_inbox, filings, authority_returns, trace restart identity");
}
