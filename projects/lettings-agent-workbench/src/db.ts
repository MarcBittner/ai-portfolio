export interface Db {
  kind: string;
  query<T = Record<string, unknown>>(sql: string, params?: unknown[]): Promise<T[]>;
  close(): Promise<void>;
}

const SCHEMA = [
  `create table if not exists runs (id serial primary key, workflow text not null, version text not null, property text not null,
     message text not null, status text not null, decision jsonb, reason text, reader text not null, created timestamptz not null default now())`,
  `create table if not exists steps (id serial primary key, run_id int not null references runs(id) on delete cascade, seq int not null,
     name text not null, kind text not null, status text not null, ms int not null, detail jsonb not null)`,
  `create table if not exists outbox (run_id int not null references runs(id) on delete cascade, tool text not null, payload jsonb not null,
     primary key (run_id, tool))`,
  `create table if not exists visitor_feedback (id serial primary key, visitor text not null, workflow text not null, property text not null,
     message text not null, expected text not null, unique (visitor, workflow, property, message))`,
];

export async function openDb(url = process.env.DATABASE_URL): Promise<Db> {
  let db: Db;
  if (url) {
    const { default: pg } = await import("pg");
    const pool = new pg.Pool({ connectionString: url, max: 4 });
    db = {
      kind: "PostgreSQL",
      query: async <T>(sql: string, params: unknown[] = []) => (await pool.query(sql, params)).rows as T[],
      close: () => pool.end(),
    };
  } else {
    const { PGlite } = await import("@electric-sql/pglite");
    const lite = new PGlite();
    db = {
      kind: "embedded PostgreSQL (PGlite)",
      query: async <T>(sql: string, params: unknown[] = []) => (await lite.query(sql, params)).rows as T[],
      close: () => lite.close(),
    };
  }
  for (const s of SCHEMA) await db.query(s);
  return db;
}
