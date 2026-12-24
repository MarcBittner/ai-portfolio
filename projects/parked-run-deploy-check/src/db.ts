import { Pool, types, type PoolClient } from 'pg';

types.setTypeParser(20, Number);
types.setTypeParser(1700, Number);

export type Client = Pick<PoolClient, 'query'>;
export interface Db extends Client { tx<T>(f: (c: Client) => Promise<T>): Promise<T> }

const SCHEMA = `
create sequence if not exists tick;
create table if not exists workspaces (ws text primary key, seen timestamptz not null default now());
create table if not exists versions (
  ws text not null references workspaces on delete cascade, workflow text not null, version int not null,
  source text not null, primary key (ws, workflow, version));
create table if not exists runs (
  ws text not null references workspaces on delete cascade, id text not null, workflow text not null, version int not null,
  event jsonb not null, event_key text not null, status text not null default 'queued', error text,
  lease_by text, lease_until timestamptz, turn int not null default 0, kill_next boolean not null default false, n bigint not null default nextval('tick'),
  primary key (ws, id), unique (ws, workflow, event_key));
create index if not exists runs_open on runs (n) where status in ('queued', 'running');
create table if not exists journal (
  n bigint primary key default nextval('tick'), ws text not null, run text not null, step text not null, kind text not null, tool text,
  effect text not null, input jsonb not null, output jsonb not null, version int not null, worker text not null, note text,
  tokens_in int not null default 0, tokens_out int not null default 0, cost numeric not null default 0, void boolean not null default false,
  foreign key (ws, run) references runs on delete cascade);
create unique index if not exists journal_once on journal (ws, run, step) where not void;
create table if not exists cards (
  id bigint primary key default nextval('tick'), ws text not null, run text not null, step text not null, question jsonb not null,
  version int not null, status text not null default 'open', asked timestamptz not null default now(),
  foreign key (ws, run) references runs on delete cascade);
create unique index if not exists cards_open on cards (ws, run) where status = 'open';
create table if not exists log (
  n bigint primary key default nextval('tick'), ws text not null, run text not null, text text not null, tone text not null default 'info',
  foreign key (ws, run) references runs on delete cascade);
create table if not exists ledger (
  n bigint primary key default nextval('tick'), ws text not null, run text not null, key text not null, tool text not null,
  input jsonb not null, calls int not null default 1, unique (ws, key), foreign key (ws, run) references runs on delete cascade);
`;

export function open(url = process.env.DATABASE_URL): Db & { pool: Pool } {
  const pool = new Pool({ connectionString: url, max: 6 });
  pool.on('error', (e) => console.error('database connection lost:', e.message));
  return {
    pool,
    query: pool.query.bind(pool) as Db['query'],
    async tx(f) {
      const c = await pool.connect();
      try {
        await c.query('begin');
        const out = await f(c);
        await c.query('commit');
        return out;
      } catch (e) {
        await c.query('rollback').catch(() => undefined);
        throw e;
      } finally { c.release(); }
    },
  };
}

/** Lets the engine run inside a transaction that is already open. */
export const inside = (c: Client): Db => ({ query: c.query.bind(c) as Db['query'], tx: (f) => f(c) });

export async function migrate(db: Db) {
  await db.tx(async (c) => {
    await c.query('select pg_advisory_xact_lock(4711)');
    await c.query(SCHEMA);
  });
}
