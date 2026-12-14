import { PGlite } from "@electric-sql/pglite";
import { BUSINESSES, CONSUMERS } from "./data.ts";

const SCHEMA = `
create table businesses (id text primary key, name text not null, purpose text not null, allowed text[] not null);
create table consumers (id text primary key, name text not null);
create table record_fields (
  consumer_id text not null references consumers,
  field text not null,
  value text not null,
  primary key (consumer_id, field)
);
create table consents (
  id serial primary key,
  consumer_id text not null references consumers,
  business_id text not null references businesses,
  fields text[] not null,
  expires_at timestamptz not null,
  revoked_at timestamptz
);
create index consents_lookup on consents (business_id, consumer_id) where revoked_at is null;
create table access_log (
  seq integer primary key,
  at text not null,
  business_id text not null,
  consumer_id text not null,
  action text not null,
  fields text[] not null,
  prev_hash text not null,
  hash text not null
);

create role api_reader nologin;
grant select on record_fields, consents, businesses to api_reader;

alter table record_fields enable row level security;
create policy consented_field on record_fields for select to api_reader using (
  exists (
    select 1 from consents c join businesses b on b.id = c.business_id
    where c.consumer_id = record_fields.consumer_id
      and c.business_id = current_setting('app.business', true)
      and c.revoked_at is null
      and c.expires_at > now()
      and record_fields.field = any (c.fields)
      and record_fields.field = any (b.allowed)
  )
);
`;

export async function seed(db: PGlite): Promise<void> {
  await db.exec("reset role; drop schema public cascade; create schema public; grant usage on schema public to public; drop role if exists api_reader;");
  await db.exec(SCHEMA);
  for (const b of BUSINESSES)
    await db.query("insert into businesses values ($1, $2, $3, $4)", [b.id, b.name, b.purpose, b.allowed]);
  for (const c of CONSUMERS) {
    await db.query("insert into consumers values ($1, $2)", [c.id, c.name]);
    for (const [field, value] of Object.entries(c.record))
      await db.query("insert into record_fields values ($1, $2, $3)", [c.id, field, value]);
  }
  await db.query(
    "insert into consents (consumer_id, business_id, fields, expires_at) values ('c-1001', 'pharmacy-app', $1, now() + interval '30 days')",
    [["allergies", "medications", "date_of_birth"]],
  );
}

export async function openDb(): Promise<PGlite> {
  const db = new PGlite();
  await seed(db);
  return db;
}
