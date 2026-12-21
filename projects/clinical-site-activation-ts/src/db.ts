import pg from "pg";

export interface Result<T> { rows: T[]; affectedRows?: number }
export interface Queryable {
  query<T = any>(sql: string, params?: unknown[]): Promise<Result<T>>;
  exec(sql: string): Promise<unknown>;
}
export interface Db extends Queryable {
  transaction<R>(fn: (tx: Queryable) => Promise<R>): Promise<R>;
  end(): Promise<void>;
}

export const STATUSES = ["planned", "contracting", "irb_review", "training", "active", "paused"] as const;
export type Status = (typeof STATUSES)[number];
export const CHECKLIST = ["contract_signed", "irb_approved", "staff_trained", "equipment_ready"] as const;
export type Item = (typeof CHECKLIST)[number];

export const MIGRATIONS = [
  {
    version: 1,
    name: "studies_sites_checklist",
    sql: `
create table studies (id serial primary key, code text not null unique, title text not null);
create table sites (
  id serial primary key,
  study_id int not null references studies(id),
  name text not null,
  region text not null,
  kind text not null check (kind in ('clinic','mobile','center')),
  status text not null check (status in ('planned','contracting','irb_review','training','active','paused')),
  capacity_per_day int not null check (capacity_per_day between 1 and 50),
  version int not null default 1
);
create index sites_status_idx on sites (status, id);
create table site_checklist (
  site_id int not null references sites(id) on delete cascade,
  item text not null,
  done boolean not null default false,
  primary key (site_id, item)
);`,
  },
  {
    version: 2,
    name: "visits_audit",
    sql: `
create table visits (
  id serial primary key,
  site_id int not null references sites(id),
  day date not null,
  participant_ref text not null,
  idem_key text not null unique,
  created_at timestamptz not null default now()
);
create index visits_site_day_idx on visits (site_id, day);
create table audit_log (
  id serial primary key,
  at timestamptz not null default now(),
  actor text not null,
  action text not null,
  site_id int,
  detail jsonb not null default '{}'
);`,
  },
];

export async function migrate(db: Db): Promise<number[]> {
  await db.exec("create table if not exists schema_migrations (version int primary key, name text not null, applied_at timestamptz not null default now())");
  const done = new Set((await db.query<{ version: number }>("select version from schema_migrations")).rows.map((r) => r.version));
  const ran: number[] = [];
  for (const m of MIGRATIONS) {
    if (done.has(m.version)) continue;
    await db.transaction(async (tx) => {
      await tx.exec(m.sql);
      await tx.query("insert into schema_migrations (version, name) values ($1,$2)", [m.version, m.name]);
    });
    ran.push(m.version);
  }
  return ran;
}

export async function seed(db: Db): Promise<void> {
  await db.exec("truncate visits, audit_log, site_checklist, sites, studies restart identity cascade");
  await db.query("insert into studies (code, title) values ($1,$2)", ["CT-2027-A", "Community cardiometabolic screening study"]);
  const places = ["Livonia", "Las Vegas", "San Antonio", "Tulsa", "Fresno", "Dayton", "Mesa", "Boise", "Macon", "Reno", "Akron", "Tampa"];
  const kinds = ["center", "clinic", "mobile"] as const;
  const cycle: Status[] = ["active", "active", "training", "irb_review", "contracting", "planned", "active", "paused"];
  const done: Record<Status, number> = { planned: 0, contracting: 0, irb_review: 1, training: 2, active: 4, paused: 4 };
  for (let i = 0; i < 24; i++) {
    const status = cycle[i % cycle.length];
    const place = places[i % places.length];
    const kind = kinds[i % kinds.length];
    const name = `${place} ${kind === "center" ? "Research Center" : kind === "clinic" ? "Community Clinic" : "Mobile Unit"}${i >= places.length ? " II" : ""}`;
    const r = await db.query<{ id: number }>(
      "insert into sites (study_id, name, region, kind, status, capacity_per_day) values (1,$1,$2,$3,$4,$5) returning id",
      [name, place, kind, status, 2 + (i % 4)],
    );
    const id = r.rows[0].id;
    for (const [n, item] of CHECKLIST.entries()) {
      await db.query("insert into site_checklist (site_id, item, done) values ($1,$2,$3)", [id, item, n < done[status]]);
    }
  }
}

function wrapPool(pool: pg.Pool): Db {
  const over = (c: pg.Pool | pg.PoolClient): Queryable => ({
    async query<T>(sql: string, params?: unknown[]) {
      const r = await c.query(sql, params as any[]);
      return { rows: r.rows as T[], affectedRows: r.rowCount ?? 0 };
    },
    async exec(sql: string) {
      await c.query(sql);
    },
  });
  return {
    ...over(pool),
    async transaction<R>(fn: (tx: Queryable) => Promise<R>) {
      const c = await pool.connect();
      try {
        await c.query("begin");
        const out = await fn(over(c));
        await c.query("commit");
        return out;
      } catch (e) {
        await c.query("rollback");
        throw e;
      } finally {
        c.release();
      }
    },
    end: () => pool.end(),
  };
}

export async function connect(): Promise<Db> {
  if (process.env.DATABASE_URL) return wrapPool(new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 8 }));
  if (process.env.PGHOST) return wrapPool(new pg.Pool({ max: 8 }));
  const { PGlite } = await import("@electric-sql/pglite");
  const lite = new PGlite();
  return {
    query: (sql, params) => lite.query(sql, params as any[]) as Promise<Result<any>>,
    exec: (sql) => lite.exec(sql),
    transaction: (fn) => lite.transaction((tx) => fn(tx as unknown as Queryable)),
    end: () => lite.close(),
  };
}

export async function openDb(): Promise<Db> {
  const db = await connect();
  await db.exec("drop schema if exists public cascade; create schema public");
  await migrate(db);
  await seed(db);
  return db;
}
