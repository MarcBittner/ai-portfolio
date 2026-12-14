import { PGlite } from "@electric-sql/pglite";

const SCHEMA = `
create table tenant_tax (tenant_id text primary key, rate_bp int not null);
create table orders (
  id serial primary key,
  tenant_id text not null,
  idem_key text not null,
  order_no text not null,
  amount_cents int not null,
  status text not null default 'new',
  unique (tenant_id, idem_key)
);
create table ledger (
  tenant_id text not null,
  order_id int not null,
  account text not null,
  debit_cents int not null default 0,
  credit_cents int not null default 0,
  primary key (tenant_id, order_id, account)
);
create function calc_tax(a int, r int) returns int language sql immutable as
  'select ((a::bigint * r + 5000) / 10000)::int';`;

export async function openDb(): Promise<PGlite> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  return db;
}

export const LEGACY_PROCEDURE = `-- SQL Server, as found
CREATE PROCEDURE dbo.CalcTax @Amount INT, @RateBp INT, @Tax INT OUTPUT AS
  SET @Tax = CAST(ROUND(@Amount * @RateBp / 10000.0, 0) AS INT);`;

export const MIGRATED_FUNCTION = `-- PostgreSQL, kept as the reference
create function calc_tax(a int, r int) returns int language sql immutable as
  'select ((a::bigint * r + 5000) / 10000)::int';`;
