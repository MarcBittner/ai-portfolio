import pg from "pg";

const SCHEMA = `
create table if not exists codes (code text primary key, creator text not null);
create table if not exists rates (campaign text, creator text, rate_bps int not null check (rate_bps between 0 and 10000), primary key (campaign, creator));
create table if not exists events (
  event_id text primary key,
  order_id text not null,
  payload jsonb not null,
  deliveries int not null default 1,
  received_at timestamptz not null default clock_timestamp()
);
create index if not exists events_order on events (order_id);
create table if not exists jobs (
  id bigserial primary key,
  event_id text not null unique references events on delete cascade,
  state text not null default 'ready' check (state in ('ready','running','done','dead')),
  attempts int not null default 0,
  run_at timestamptz not null default clock_timestamp(),
  lease_until timestamptz,
  last_error text
);
create index if not exists jobs_due on jobs (state, run_at);
create table if not exists ledger (
  id bigserial primary key,
  order_id text not null,
  kind text not null check (kind in ('credit','reverse')),
  creator text not null,
  cents int not null,
  unique (order_id, kind)
);
create table if not exists trace (
  id bigserial primary key,
  order_id text not null,
  at timestamptz not null default clock_timestamp(),
  note text not null
);
create index if not exists trace_order on trace (order_id);
create table if not exists control (one int primary key default 1 check (one = 1), crash_next boolean not null default false, batch int not null default 0, beat timestamptz, killed_on text);
insert into control default values on conflict do nothing;
`;

export const CAMPAIGNS = ["Autumn skincare", "Trail shoe launch", "Winter cookware"] as const;
export const CREATORS = [
  { creator: "@maple.makes", code: "MAPLE10" },
  { creator: "@runwithjo", code: "JO15" },
  { creator: "@kettle.and.co", code: "KETTLE" },
  { creator: "@quiet.shelf", code: "SHELF5" },
] as const;
export const MISSING = { campaign: "Winter cookware", creator: "@kettle.and.co", rateBps: 1200 } as const;

export function openPool(): pg.Pool {
  const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 6 });
  pool.on("error", (e) => console.error("database connection lost:", e.message));
  return pool;
}

export async function tx<T>(pool: pg.Pool, body: (c: pg.PoolClient) => Promise<T>): Promise<T> {
  const c = await pool.connect();
  try {
    await c.query("begin");
    const out = await body(c);
    await c.query("commit");
    return out;
  } catch (e) {
    await c.query("rollback");
    throw e;
  } finally {
    c.release();
  }
}

async function seed(c: pg.PoolClient): Promise<void> {
  for (const { creator, code } of CREATORS) {
    await c.query("insert into codes values ($1,$2) on conflict do nothing", [code, creator]);
    for (const [i, campaign] of CAMPAIGNS.entries()) {
      if (campaign === MISSING.campaign && creator === MISSING.creator) continue;
      await c.query("insert into rates values ($1,$2,$3) on conflict do nothing", [campaign, creator, 800 + i * 200]);
    }
  }
}

export async function migrate(pool: pg.Pool): Promise<void> {
  await tx(pool, async (c) => {
    await c.query("select pg_advisory_xact_lock(1)");
    await c.query(SCHEMA);
    await seed(c);
  });
}

export async function reset(pool: pg.Pool): Promise<void> {
  await tx(pool, async (c) => {
    await c.query("truncate codes, rates, events, jobs, ledger, trace restart identity cascade");
    await c.query("update control set crash_next = false, batch = 0, killed_on = null");
    await seed(c);
  });
}
