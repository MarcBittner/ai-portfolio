import { readFileSync } from "node:fs";
import { join } from "node:path";
import pg from "pg";

const keep = globalThis as unknown as { deskPool?: pg.Pool; deskReady?: Promise<unknown> };

export function pool(): pg.Pool {
  keep.deskPool ??= new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 8 });
  // An idle connection that drops would otherwise end the process.
  if (!keep.deskPool.listenerCount("error")) keep.deskPool.on("error", () => console.error(JSON.stringify({ event: "db.connection_lost" })));
  return keep.deskPool;
}

export async function ready(): Promise<pg.Pool> {
  keep.deskReady ??= pool().query(readFileSync(join(process.cwd(), "db/schema.sql"), "utf8"));
  try {
    await keep.deskReady;
  } catch (e) {
    keep.deskReady = undefined;
    throw e;
  }
  return pool();
}

export async function tx<T>(work: (c: pg.PoolClient) => Promise<T>): Promise<T> {
  const c = await (await ready()).connect();
  try {
    await c.query("begin");
    const out = await work(c);
    await c.query("commit");
    return out;
  } catch (e) {
    await c.query("rollback").catch(() => {});
    throw e;
  } finally {
    c.release();
  }
}
