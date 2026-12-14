import { PGlite } from "@electric-sql/pglite";
import { SCHEMA } from "./schema";
import { seed } from "./samples";

export type Db = PGlite;

export async function openDb(): Promise<Db> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  await seed(db);
  return db;
}
