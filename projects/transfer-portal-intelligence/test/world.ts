import { PGlite } from "@electric-sql/pglite";
import { pg_trgm } from "@electric-sql/pglite/contrib/pg_trgm";
import { readFileSync, readdirSync } from "fs";
import { join } from "path";
import { CONFERENCES, SCHOOLS, schoolAliases } from "../lib/domain";
import { generate, type World } from "../lib/gen";

export const VISITOR = "00000000-0000-4000-8000-000000000001";
const DIR = join(__dirname, "../supabase/migrations");

// The migrations and the generated data in a real Postgres, with the parts of the auth schema they use.
export async function database(): Promise<{ db: PGlite; world: World; rpc: <T>(fn: string, ...args: unknown[]) => Promise<T> }> {
  const db = new PGlite({ extensions: { pg_trgm } });
  await db.exec(`create role anon; create role authenticated; create role service_role; create schema auth;
    create table auth.users (id uuid primary key); grant usage on schema auth to authenticated;
    create function auth.uid() returns uuid language sql stable as $$ select '${VISITOR}'::uuid $$;`);
  for (const f of readdirSync(DIR).sort()) await db.exec(readFileSync(join(DIR, f), "utf8"));
  const world = generate();
  const put = (table: string, rows: object[]) =>
    db.query(`insert into ${table} (${Object.keys(rows[0]).map((k) => `"${k}"`).join(",")}) select ${Object.keys(rows[0]).map((k) => `"${k}"`).join(",")} from json_populate_recordset(null::${table}, $1::json)`, [JSON.stringify(rows)]);
  await put("conferences", [...CONFERENCES]);
  await put("schools", SCHOOLS.map((s) => ({ id: s.id, name: s.name, conf_id: s.conf, aliases: schoolAliases(s.name) })));
  await put("athletes", world.athletes);
  await put("events", world.events);
  await put("source_records", world.records);
  await put("links", world.links);
  await put("review_items", world.reviews);
  await put("truth_key", world.truth);
  await db.exec(`insert into auth.users values ('${VISITOR}'); insert into visitors values ('${VISITOR}', 1, 0, 0); set role authenticated;`);
  const rpc = async <T>(fn: string, ...args: unknown[]) =>
    (await db.query<{ v: T }>(`select ${fn}(${args.map((_, i) => `$${i + 1}`).join(",")}) as v`, args)).rows[0].v;
  return { db, world, rpc };
}
