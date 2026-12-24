import pg from "pg";
import type { Pool, PoolClient } from "pg";
import { readSql } from "./config.ts";

pg.types.setTypeParser(pg.types.builtins.DATE, (text) => text);

export function openPool(url: string): Pool {
  const pool = new pg.Pool({ connectionString: url, max: 3, statement_timeout: 20_000 });
  pool.on("error", (error) => console.error("idle database connection failed:", error.message));
  return pool;
}

const ready = new WeakSet<PoolClient>();

export async function transaction<T>(pool: Pool, work: (client: PoolClient) => Promise<T>): Promise<T> {
  const client = await pool.connect();
  let broken: Error | undefined;
  try {
    if (!ready.has(client)) {
      await client.query(readSql("replay.sql"));
      ready.add(client);
    }
    await client.query("BEGIN");
    const result = await work(client);
    await client.query("COMMIT");
    return result;
  } catch (error) {
    await client.query("ROLLBACK").catch((e: Error) => { broken = e; });
    throw error;
  } finally {
    client.release(broken);
  }
}
