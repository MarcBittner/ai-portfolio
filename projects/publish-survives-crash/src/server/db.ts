import { drizzle } from 'drizzle-orm/node-postgres';
import { boolean, integer, pgSchema, primaryKey, serial, text, timestamp } from 'drizzle-orm/pg-core';
import pg from 'pg';

export const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL ?? 'postgres://app@127.0.0.1:5432/postgres', max: Number(process.env.PG_POOL ?? 4) });
export const db = drizzle(pool);

const platform = pgSchema('platform');
export const visitors = platform.table('visitors', {
  id: text('id').primaryKey(),
  liveVersion: integer('live_version').notNull().default(1),
  run: integer('run').notNull().default(0),
  broken: boolean('broken').notNull().default(false),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
});
export const versions = platform.table('versions', {
  visitor: text('visitor').notNull(),
  number: integer('number').notNull(),
  source: text('source').notNull(),
  hash: text('hash'),
  bundle: text('bundle'),
}, (t) => [primaryKey({ columns: [t.visitor, t.number] })]);
export const migrations = platform.table('migrations', {
  visitor: text('visitor').notNull(),
  name: text('name').notNull(),
}, (t) => [primaryKey({ columns: [t.visitor, t.name] })]);
export const previews = platform.table('previews', {
  visitor: text('visitor').notNull(),
  hash: text('hash').notNull(),
}, (t) => [primaryKey({ columns: [t.visitor, t.hash] })]);
export const switches = platform.table('switches', {
  id: serial('id').primaryKey(),
  runId: text('run_id').notNull().unique(),
  visitor: text('visitor').notNull(),
  toVersion: integer('to_version').notNull(),
});

export const DDL = `
create schema if not exists platform;
create table if not exists platform.visitors (id text primary key, live_version int not null default 1, run int not null default 0,
  broken boolean not null default false, created_at timestamptz not null default now());
create table if not exists platform.versions (visitor text not null, number int not null, source text not null, hash text, bundle text, primary key (visitor, number));
create table if not exists platform.migrations (visitor text not null, name text not null, primary key (visitor, name));
create table if not exists platform.previews (visitor text not null, hash text not null, primary key (visitor, hash));
create table if not exists platform.switches (id serial primary key, run_id text not null unique, visitor text not null, to_version int not null);
`;

// Visitor ids are checked against this before they are ever put into a schema name.
export const ID = /^[a-f0-9]{16}$/;
export function appSchema(visitor: string): string {
  if (!ID.test(visitor)) throw new Error('bad visitor id');
  return `"app_${visitor}"`;
}
