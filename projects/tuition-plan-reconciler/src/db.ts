import { PGlite } from "@electric-sql/pglite";

export type Space = "plan" | "day" | "evals";

const tables = (s: Space) => `
create schema ${s};
create table ${s}.installments (
  id text primary key,
  student text not null,
  label text not null,
  amount_cents int not null,
  due text not null,
  stored_status text
);
create table ${s}.processor_txns (
  ref text primary key,
  idempotency_key text unique,
  kind text not null check (kind in ('payment','refund')),
  installment_id text not null,
  amount_cents int not null,
  fee_cents int not null default 0,
  settled boolean not null default true,
  day text not null default 'today'
);
create table ${s}.webhook_inbox (event_id text primary key);
create table ${s}.ledger (
  dedupe_key text primary key,
  ref text not null,
  installment_id text not null,
  amount_cents int not null,
  day text not null default 'today'
);
create table ${s}.school (
  dedupe_key text primary key,
  ref text not null,
  installment_id text not null,
  amount_cents int not null,
  entered_by text not null default 'webhook',
  day text not null default 'today'
);
create table ${s}.trace (seq serial primary key, actor text not null, event text not null, detail text not null);`;

export async function openDb(): Promise<PGlite> {
  const db = new PGlite();
  for (const s of ["plan", "day", "evals"] as const) await db.exec(tables(s));
  return db;
}

export async function reset(db: PGlite, s: Space): Promise<void> {
  await db.exec(`truncate ${["installments", "processor_txns", "webhook_inbox", "ledger", "school", "trace"].map((t) => `${s}.${t}`).join(", ")} restart identity`);
}
