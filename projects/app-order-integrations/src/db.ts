import pg from "pg";

export const SERVICES = ["payments", "email", "push"] as const;
export type Service = (typeof SERVICES)[number];

const SCHEMA = `
create table if not exists orders (
  id serial primary key,
  request_key text unique,
  buyer text not null,
  email text not null,
  cents int not null,
  status text not null default 'confirmed' check (status in ('confirmed','cancelled','failed')),
  created_at timestamptz not null default clock_timestamp()
);
create table if not exists deliveries (
  id serial primary key,
  order_id int not null references orders(id) on delete cascade,
  service text not null,
  action text not null,
  state text not null default 'waiting' check (state in ('waiting','sending','done','needs_fix','skipped')),
  attempts int not null default 0,
  next_at timestamptz not null default clock_timestamp(),
  last_error text,
  created_at timestamptz not null default clock_timestamp(),
  unique (order_id, action)
);
create index if not exists deliveries_due on deliveries (service, next_at) where state in ('waiting','sending');
create table if not exists outside_calls (
  id serial primary key,
  service text not null,
  action text not null,
  order_id int not null,
  idem_key text,
  performed boolean not null
);
create unique index if not exists performed_once on outside_calls (service, idem_key) where performed and idem_key is not null;
`;

export async function openDb(url = process.env.DATABASE_URL): Promise<pg.Pool> {
  const pool = new pg.Pool({ connectionString: url, max: 12 });
  pool.on("error", (e) => console.error("database connection lost:", e.message));
  await pool.query(SCHEMA);
  return pool;
}

export async function tx<T>(pool: pg.Pool, fn: (c: pg.PoolClient) => Promise<T>): Promise<T> {
  const c = await pool.connect();
  try {
    await c.query("begin");
    const out = await fn(c);
    await c.query("commit");
    return out;
  } catch (e) {
    await c.query("rollback");
    throw e;
  } finally {
    c.release();
  }
}
