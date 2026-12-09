import { PGlite } from "@electric-sql/pglite";
import { vector as pgvector } from "@electric-sql/pglite-pgvector";
import { cosineDistance, sql } from "drizzle-orm";
import { integer, pgTable, serial, text, vector } from "drizzle-orm/pg-core";
import { drizzle } from "drizzle-orm/pglite";
import { ACCOUNTS, PLAYBOOK } from "./data.ts";
import { DIMS, embed } from "./embed.ts";

export const accounts = pgTable("accounts", {
  id: serial("id").primaryKey(), tenant: text("tenant").notNull(), name: text("name").notNull(),
  seats: integer("seats").notNull(), seatPrice: integer("seat_price").notNull(),
  hoursSavedPerSeat: integer("hours_saved").notNull(), hourlyCost: integer("hourly_cost").notNull(),
  usagePct: integer("usage_pct").notNull(), renewalDays: integer("renewal_days").notNull(), note: text("note").notNull(),
});
export const playbook = pgTable("playbook", {
  id: serial("id").primaryKey(), tenant: text("tenant").notNull(), title: text("title").notNull(),
  body: text("body").notNull(), embedding: vector("embedding", { dimensions: DIMS }).notNull(),
});
export const outbox = pgTable("outbox", {
  id: serial("id").primaryKey(), tenant: text("tenant").notNull(), account: text("account").notNull(),
  body: text("body").notNull(), status: text("status").notNull().default("queued"),
});

const DDL = `
create extension if not exists vector;
create table accounts (id serial primary key, tenant text not null, name text not null, seats int not null, seat_price int not null,
  hours_saved int not null, hourly_cost int not null, usage_pct int not null, renewal_days int not null, note text not null);
create table playbook (id serial primary key, tenant text not null, title text not null, body text not null, embedding vector(${DIMS}) not null);
create index on playbook using hnsw (embedding vector_cosine_ops);
create table outbox (id serial primary key, tenant text not null, account text not null, body text not null, status text not null default 'queued');
create role agent;
grant select on accounts, playbook to agent;
grant select, insert on outbox to agent;
grant usage on sequence outbox_id_seq to agent;
alter table accounts enable row level security;
alter table playbook enable row level security;
alter table outbox enable row level security;
create policy t on accounts using (tenant = current_setting('app.tenant', true));
create policy t on playbook using (tenant = current_setting('app.tenant', true));
create policy t on outbox using (tenant = current_setting('app.tenant', true));
`;

const SNAPSHOT = new URL("../dist/db.tar.gz", import.meta.url);

async function seed(client: PGlite) {
  await client.exec(DDL);
  const db = drizzle(client);
  await db.insert(accounts).values(ACCOUNTS);
  await db.insert(playbook).values(PLAYBOOK.map((p) => ({ ...p, embedding: embed(`${p.title} ${p.body}`) })));
}

// initdb at boot peaks near 900 MB; the image ships a seeded snapshot so the running container does not pay that.
export async function openDb({ useSnapshot = false } = {}) {
  const file = Bun.file(SNAPSHOT);
  const snapshot = useSnapshot && (await file.exists()) ? file : undefined;
  const client = await PGlite.create({ extensions: { vector: pgvector }, loadDataDir: snapshot });
  if (!snapshot) await seed(client);
  const db = drizzle(client);

  type Tx = Parameters<Parameters<typeof db.transaction>[0]>[0];
  // Every agent query runs as a non-owner role, so row-level security applies even if a query forgets its tenant filter.
  const asTenant = <T>(tenant: string, fn: (tx: Tx) => Promise<T>): Promise<T> =>
    db.transaction(async (tx) => {
      await tx.execute(sql`select set_config('app.tenant', ${tenant}, true)`);
      await tx.execute(sql`set local role agent`);
      return fn(tx);
    });

  return {
    client,
    asTenant,
    listAccounts: (tenant: string) => asTenant(tenant, (tx) => tx.select().from(accounts)),
    search: (tenant: string, query: string, k = 2) =>
      asTenant(tenant, (tx) => {
        const distance = cosineDistance(playbook.embedding, embed(query));
        return tx.select({ id: playbook.id, title: playbook.title, body: playbook.body, score: sql<number>`1 - (${distance})` })
          .from(playbook).orderBy(distance).limit(k);
      }),
  };
}
export type Db = Awaited<ReturnType<typeof openDb>>;
