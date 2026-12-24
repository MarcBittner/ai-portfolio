import { readFile } from "node:fs/promises";
import path from "node:path";
import pg from "pg";

pg.types.setTypeParser(1082, (v) => v); // dates stay "2026-10-19", whatever the time zone of the server
pg.types.setTypeParser(20, Number); // ids here are far below 2^53

export type Client = pg.PoolClient;
const store = globalThis as unknown as { pool?: pg.Pool; ready?: Promise<void> };

export function pool(): pg.Pool {
  if (!store.pool) {
    store.pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 12, connectionTimeoutMillis: 5_000 });
    store.pool.on("error", (e) => console.error("idle database connection failed:", e.message));
  }
  return store.pool;
}

export function ready(): Promise<void> {
  store.ready ??= (async () => {
    const sql = await readFile(path.join(process.cwd(), "db/schema.sql"), "utf8");
    // Two starts at once would trip over each other in CREATE ... IF NOT EXISTS.
    await pool().query(`BEGIN; SELECT pg_advisory_xact_lock(7201); ${sql}; COMMIT`);
  })().catch((e) => {
    store.ready = undefined;
    throw e;
  });
  return store.ready;
}

export async function tx<T>(fn: (c: Client) => Promise<T>): Promise<T> {
  await ready();
  const c = await pool().connect();
  let broken: Error | undefined;
  try {
    await c.query("BEGIN");
    const out = await fn(c);
    await c.query("COMMIT");
    return out;
  } catch (e) {
    await c.query("ROLLBACK").catch((x: Error) => { broken = x; });
    throw e;
  } finally {
    c.release(broken);
  }
}
