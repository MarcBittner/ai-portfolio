import { PGlite } from "@electric-sql/pglite";

const SCHEMA = `
create table accounts (
  id serial primary key,
  name text not null,
  status text not null default 'applied' check (status in ('applied','kyc_passed','active'))
);
create table entries (
  id serial primary key,
  account text not null,
  ref text not null,
  delta_cents int not null,
  unique (account, ref)
);
create index entries_account on entries (account);
create table payouts (
  id serial primary key,
  account_id int not null references accounts(id),
  idem_key text not null,
  amount_cents int not null check (amount_cents > 0),
  status text not null default 'queued' check (status in ('queued','paid','stuck')),
  build text not null default 'v1',
  unique (account_id, idem_key)
);
create table outbox (
  id serial primary key,
  payout_id int not null unique references payouts(id),
  attempts int not null default 0,
  next_at int not null default 0,
  state text not null default 'pending' check (state in ('pending','sent','dead'))
);`;

export async function openDb(): Promise<PGlite> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  return db;
}
