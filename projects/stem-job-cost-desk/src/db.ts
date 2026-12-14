import { PGlite } from "@electric-sql/pglite";
import { sql } from "drizzle-orm";
import { drizzle } from "drizzle-orm/pglite";
import { index, integer, pgTable, primaryKey, serial, text, timestamp, unique } from "drizzle-orm/pg-core";
import { TRACKS } from "./data.ts";

export const tracks = pgTable("tracks", {
  id: text("id").primaryKey(), title: text("title").notNull(), bpm: integer("bpm").notNull(),
  seconds: integer("seconds").notNull(), root: integer("root").notNull(),
});
export const jobs = pgTable("jobs", {
  id: serial("id").primaryKey(), idemKey: text("idem_key").notNull().unique(),
  trackId: text("track_id").notNull().references(() => tracks.id), op: text("op").notNull(),
  flaky: integer("flaky").notNull().default(0), status: text("status").notNull().default("queued"),
  attempts: integer("attempts").notNull().default(0), createdAt: timestamp("created_at").notNull().defaultNow(),
}, (t) => [index("jobs_status_created").on(t.status, t.createdAt)]);
export const steps = pgTable("steps", {
  jobId: integer("job_id").notNull().references(() => jobs.id), name: text("name").notNull(),
  attempt: integer("attempt").notNull(), ms: integer("ms").notNull(),
}, (t) => [primaryKey({ columns: [t.jobId, t.name] })]);
export const ledger = pgTable("ledger", {
  id: serial("id").primaryKey(), jobId: integer("job_id").notNull().references(() => jobs.id),
  kind: text("kind").notNull(), ref: text("ref").notNull(), units: integer("units").notNull(), microUsd: integer("micro_usd").notNull(),
}, (t) => [unique("ledger_once").on(t.jobId, t.kind, t.ref), index("ledger_job").on(t.jobId)]);
export const deliveries = pgTable("deliveries", {
  trackId: text("track_id").notNull(), stem: text("stem").notNull(),
  gets: integer("gets").notNull().default(0), bytes: integer("bytes").notNull().default(0),
}, (t) => [primaryKey({ columns: [t.trackId, t.stem] })]);

const DDL = `
create table tracks (id text primary key, title text not null, bpm int not null, seconds int not null, root int not null);
create table jobs (id serial primary key, idem_key text not null unique, track_id text not null references tracks(id), op text not null,
  flaky int not null default 0, status text not null default 'queued', attempts int not null default 0, created_at timestamp not null default now());
create index jobs_status_created on jobs (status, created_at);
create table steps (job_id int not null references jobs(id), name text not null, attempt int not null, ms int not null, primary key (job_id, name));
create table ledger (id serial primary key, job_id int not null references jobs(id), kind text not null, ref text not null,
  units int not null, micro_usd int not null, constraint ledger_once unique (job_id, kind, ref));
create index ledger_job on ledger (job_id);
create table deliveries (track_id text not null, stem text not null, gets int not null default 0, bytes int not null default 0, primary key (track_id, stem));
`;

const SNAPSHOT = new URL("../dist/db.tar.gz", import.meta.url);

// initdb at boot is memory-heavy; the image ships a seeded snapshot so the running container does not pay for it.
export async function openDb({ useSnapshot = false } = {}) {
  const file = Bun.file(SNAPSHOT);
  const snapshot = useSnapshot && (await file.exists()) ? file : undefined;
  const client = await PGlite.create({ loadDataDir: snapshot });
  const db = drizzle(client);
  if (!snapshot) {
    await client.exec(DDL);
    await db.insert(tracks).values(TRACKS);
  }
  return { client, db };
}
export type Db = Awaited<ReturnType<typeof openDb>>["db"];
export { sql };
