import { PGlite } from "@electric-sql/pglite";
import { drizzle } from "drizzle-orm/pglite";
import { index, integer, pgTable, primaryKey, serial, text, uniqueIndex } from "drizzle-orm/pg-core";

export const users = pgTable("users", {
  id: text("id").primaryKey(),
  name: text("name").notNull(),
  email: text("email").notNull(),
});

export const workspaces = pgTable("workspaces", {
  id: text("id").primaryKey(),
  name: text("name").notNull(),
  plan: text("plan").notNull().default("free"),
  planEventAt: integer("plan_event_at").notNull().default(0),
});

export const members = pgTable(
  "members",
  {
    workspaceId: text("workspace_id").notNull(),
    userId: text("user_id").notNull(),
    role: text("role").notNull(),
  },
  (t) => [primaryKey({ columns: [t.workspaceId, t.userId] })],
);

export const posts = pgTable(
  "posts",
  {
    id: serial("id").primaryKey(),
    workspaceId: text("workspace_id").notNull(),
    authorId: text("author_id").notNull(),
    channel: text("channel").notNull(),
    body: text("body").notNull(),
    runAt: integer("run_at").notNull(),
    status: text("status").notNull().default("scheduled"),
    attempts: integer("attempts").notNull().default(0),
    nextAt: integer("next_at").notNull(),
    leaseUntil: integer("lease_until"),
    lastError: text("last_error"),
    externalId: text("external_id"),
  },
  (t) => [index("posts_due").on(t.status, t.nextAt)],
);

export const channelPublished = pgTable("channel_published", {
  idempotencyKey: text("idempotency_key").primaryKey(),
  channel: text("channel").notNull(),
  body: text("body").notNull(),
  externalId: text("external_id").notNull(),
});

export const billingEvents = pgTable("billing_events", {
  eventId: text("event_id").primaryKey(),
  type: text("type").notNull(),
});

export const notifications = pgTable(
  "notifications",
  {
    id: serial("id").primaryKey(),
    userId: text("user_id").notNull(),
    kind: text("kind").notNull(),
    dedupeKey: text("dedupe_key").notNull(),
    via: text("via").notNull(),
    body: text("body").notNull(),
    at: integer("at").notNull(),
  },
  (t) => [uniqueIndex("notifications_dedupe").on(t.userId, t.dedupeKey, t.via)],
);

export const mutes = pgTable("mutes", {
  userId: text("user_id").notNull(),
  kind: text("kind").notNull(),
  via: text("via").notNull(),
});

export const audit = pgTable("audit", {
  seq: serial("seq").primaryKey(),
  at: integer("at").notNull(),
  actor: text("actor").notNull(),
  client: text("client").notNull(),
  action: text("action").notNull(),
  decision: text("decision").notNull(),
  detail: text("detail").notNull(),
});

export const clock = pgTable("clock", {
  id: integer("id").primaryKey(),
  now: integer("now").notNull(),
});

const DDL = `
create table users (id text primary key, name text not null, email text not null);
create table workspaces (id text primary key, name text not null, plan text not null default 'free', plan_event_at int not null default 0);
create table members (workspace_id text not null, user_id text not null, role text not null, primary key (workspace_id, user_id));
create table posts (id serial primary key, workspace_id text not null, author_id text not null, channel text not null, body text not null,
  run_at int not null, status text not null default 'scheduled', attempts int not null default 0, next_at int not null,
  lease_until int, last_error text, external_id text);
create index posts_due on posts (status, next_at);
create table channel_published (idempotency_key text primary key, channel text not null, body text not null, external_id text not null);
create table billing_events (event_id text primary key, type text not null);
create table notifications (id serial primary key, user_id text not null, kind text not null, dedupe_key text not null, via text not null, body text not null, at int not null);
create unique index notifications_dedupe on notifications (user_id, dedupe_key, via);
create table mutes (user_id text not null, kind text not null, via text not null);
create table audit (seq serial primary key, at int not null, actor text not null, client text not null, action text not null, decision text not null, detail text not null);
create table clock (id int primary key, now int not null);`;

const SEED = `
insert into users values ('ana','Ana Reyes','ana@example.test'),('ben','Ben Okafor','ben@example.test'),('cleo','Cleo Marsh','cleo@example.test'),('dev','Dev Patel','dev@example.test');
insert into workspaces values ('fern','Fern Studio','free',0),('kiln','Kiln & Co','pro',0);
insert into members values ('fern','ana','owner'),('fern','ben','editor'),('fern','cleo','viewer'),('kiln','dev','owner');
insert into mutes values ('cleo','post.published','email');
insert into clock values (1, 0);`;

export type Db = ReturnType<typeof drizzle>;
export type Store = { client: PGlite; db: Db };

export async function openStore(): Promise<Store> {
  const client = new PGlite();
  await client.exec(DDL);
  await client.exec(SEED);
  return { client, db: drizzle(client) };
}

export async function resetStore(s: Store): Promise<void> {
  await s.client.exec(
    "truncate users, workspaces, members, posts, channel_published, billing_events, notifications, mutes, audit, clock restart identity",
  );
  await s.client.exec(SEED);
}
