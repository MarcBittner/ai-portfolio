import initSqlJs, { type Database } from "sql.js";
import { drizzle, type SQLJsDatabase } from "drizzle-orm/sql-js";
import { CLEAR_TABLES, DDL } from "./ddl";
import * as schema from "./schema";
import { seedDemo } from "./seed";

export type Db = SQLJsDatabase<typeof schema>;
export type Store = { client: Database; db: Db };

export async function createStore(opts: { seed?: boolean; now?: Date } = {}): Promise<Store> {
  const SQL = await initSqlJs();
  const client = new SQL.Database();
  client.exec(DDL);
  const db = drizzle(client, { schema });
  if (opts.seed !== false) await seedDemo(db, opts.now ?? new Date());
  return { client, db };
}

export async function resetStore(store: Store, now: Date): Promise<void> {
  store.client.exec(CLEAR_TABLES);
  await seedDemo(store.db, now);
}

let shared: Promise<Store> | null = null;

export function sharedStore(): Promise<Store> {
  if (!shared) shared = createStore({ seed: true });
  return shared;
}
