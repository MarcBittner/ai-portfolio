import { readFileSync } from "node:fs";
import pg from "pg";
import type { Entry } from "./compare.js";
import type { Dict } from "./resolve.js";

pg.types.setTypeParser(1184, (v) => new Date(v).toISOString());

export type Db = pg.Pool;
export type Tx = pg.PoolClient;

export class Conflict extends Error {}
export class NotFound extends Error {}
export class Unknown extends Error {}

export function connect(max = 6): Db {
  const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max, connectionTimeoutMillis: 5000 });
  pool.on("error", (e) => console.error("database connection lost:", e.message));
  return pool;
}

export const migrate = (db: Db) => db.query(readFileSync(new URL("./schema.sql", import.meta.url), "utf8"));

/**
 * An action outside commits on a connection of its own while the transaction of its run is open.
 * So transactions may never hold all connections, or each would wait for one that nobody gives back.
 */
const gates = new WeakMap<Db, { free: number; queue: (() => void)[] }>();
async function enter(db: Db): Promise<() => void> {
  let gate = gates.get(db);
  if (!gate) gates.set(db, (gate = { free: Math.max(1, db.options.max - 2), queue: [] }));
  const { queue } = gate;
  if (gate.free > 0) gate.free--;
  else await new Promise<void>((go) => queue.push(go));
  return () => {
    const next = queue.shift();
    if (next) next();
    else gate.free++;
  };
}

export async function tx<T>(db: Db, work: (c: Tx) => Promise<T>): Promise<T> {
  const leave = await enter(db);
  try {
    return await transaction(db, work);
  } finally {
    leave();
  }
}

async function transaction<T>(db: Db, work: (c: Tx) => Promise<T>): Promise<T> {
  const c = await db.connect();
  try {
    await c.query("begin");
    const result = await work(c);
    await c.query("commit");
    return result;
  } catch (e) {
    await c.query("rollback").catch(() => undefined);
    throw e;
  } finally {
    c.release();
  }
}

export type Run = {
  id: number; version: number; status: "running" | "waiting" | "done" | "refused" | "stuck"; waiting: string | null; until: string | null;
  rev: number; source: string; event: Dict; input: Dict; note: string | null;
};

export const lockRun = async (c: Tx, space: string, id: number): Promise<Run> => {
  const { rows } = await c.query("select * from runs where space = $1 and id = $2 for update", [space, id]);
  if (!rows[0]) throw new NotFound(`There is no run ${id}.`);
  return rows[0];
};

export const readJournal = async (c: Tx | Db, space: string, run: number): Promise<Entry[]> =>
  (await c.query("select step, kind, state, input, output, tokens, by, at from journal where space = $1 and run = $2 and replaced_in is null order by seq", [space, run])).rows;

export const write = (c: Tx, space: string, run: number, e: Entry) =>
  c.query("insert into journal (space, run, step, kind, state, input, output, tokens, by, at) values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)", [
    space, run, e.step, e.kind, e.state, JSON.stringify(e.input), JSON.stringify(e.output), e.tokens, e.by, e.at,
  ]);

export async function sourceOf(c: Tx | Db, space: string, version: number): Promise<string> {
  const { rows } = await c.query("select source from versions where space = $1 and version = $2", [space, version]);
  return rows[0].source;
}
