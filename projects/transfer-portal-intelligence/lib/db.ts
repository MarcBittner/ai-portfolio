import { PGlite } from "@electric-sql/pglite";
import { CONFERENCES, SCHOOLS, schoolAliases } from "./domain";
import { generate, type World } from "./gen";

const DDL = `
CREATE TABLE conferences (id text PRIMARY KEY, name text NOT NULL);
CREATE TABLE schools (id text PRIMARY KEY, name text NOT NULL, conf_id text NOT NULL, aliases jsonb NOT NULL);
CREATE TABLE athletes (
  id text PRIMARY KEY, first text, last text, sport text, position text, cls text, redshirt boolean, elig_left int, height int, weight int,
  home_town text, home_state text, school_id text, juco_school text, stat_label text, stat_value int, prod text, agent_base text, hs_school text, decoy text
);
CREATE INDEX ON athletes (sport, position);
CREATE TABLE events (id serial PRIMARY KEY, athlete_id text NOT NULL, day int NOT NULL, type text NOT NULL, agent text, detail text);
CREATE INDEX ON events (athlete_id, day);
CREATE TABLE source_records (id text PRIMARY KEY, feed text NOT NULL, day int NOT NULL, run_day int NOT NULL, athlete_id text, accepted boolean NOT NULL, reject_reason text, fields jsonb NOT NULL);
CREATE INDEX ON source_records (feed, run_day);
CREATE INDEX ON source_records (athlete_id);
CREATE TABLE links (record_id text PRIMARY KEY, athlete_id text NOT NULL, method text NOT NULL, score real);
CREATE TABLE review_items (record_id text PRIMARY KEY, candidates jsonb NOT NULL);
CREATE TABLE truth_key (record_id text PRIMARY KEY, athlete_id text, trap text);
CREATE TABLE stats (athlete_id text NOT NULL, season int NOT NULL, source text, games int, stat_label text, stat_value int);
CREATE INDEX ON stats (athlete_id);
CREATE TABLE provider_records (first text, last text, sport text, position text, height int, agent text, home_state text);
CREATE TABLE visitors (id text PRIMARY KEY, day int NOT NULL DEFAULT 1, created_at bigint NOT NULL, seen_at bigint NOT NULL);
CREATE TABLE decisions (visitor text NOT NULL, record_id text NOT NULL, verdict text NOT NULL, athlete_id text, PRIMARY KEY (visitor, record_id));
CREATE TABLE lists (id serial PRIMARY KEY, visitor text NOT NULL, name text NOT NULL, filters jsonb NOT NULL, seen_ids jsonb NOT NULL, seen_day int NOT NULL);
CREATE INDEX ON lists (visitor);
CREATE TABLE notes (visitor text NOT NULL, athlete_id text NOT NULL, status text, note text, PRIMARY KEY (visitor, athlete_id));
CREATE TABLE follows (visitor text NOT NULL, kind text NOT NULL, ref text NOT NULL, PRIMARY KEY (visitor, kind, ref));
`;

type Col = [string, string];
async function bulk(db: PGlite, table: string, cols: Col[], rows: object[], chunk = 1500) {
  const list = cols.map(([n, t]) => `${n} ${t}`).join(", ");
  const names = cols.map(([n]) => n).join(", ");
  for (let i = 0; i < rows.length; i += chunk) {
    await db.query(`INSERT INTO ${table} (${names}) SELECT ${names} FROM jsonb_to_recordset($1::jsonb) AS t(${list})`, [JSON.stringify(rows.slice(i, i + chunk))]);
  }
}

export async function load(db: PGlite, w: World) {
  await db.exec(DDL);
  await bulk(db, "conferences", [["id", "text"], ["name", "text"]], CONFERENCES.map((c) => ({ ...c })));
  await bulk(db, "schools", [["id", "text"], ["name", "text"], ["conf_id", "text"], ["aliases", "jsonb"]], SCHOOLS.map((s) => ({ id: s.id, name: s.name, conf_id: s.conf, aliases: schoolAliases(s.name) })));
  await bulk(db, "athletes", [
    ["id", "text"], ["first", "text"], ["last", "text"], ["sport", "text"], ["position", "text"], ["cls", "text"], ["redshirt", "boolean"], ["elig_left", "int"],
    ["height", "int"], ["weight", "int"], ["home_town", "text"], ["home_state", "text"], ["school_id", "text"], ["juco_school", "text"], ["stat_label", "text"],
    ["stat_value", "int"], ["prod", "text"], ["agent_base", "text"], ["hs_school", "text"], ["decoy", "text"],
  ], w.athletes);
  await bulk(db, "events", [["athlete_id", "text"], ["day", "int"], ["type", "text"], ["agent", "text"], ["detail", "text"]], w.events);
  await bulk(db, "source_records", [["id", "text"], ["feed", "text"], ["day", "int"], ["run_day", "int"], ["athlete_id", "text"], ["accepted", "boolean"], ["reject_reason", "text"], ["fields", "jsonb"]], w.records);
  await bulk(db, "links", [["record_id", "text"], ["athlete_id", "text"], ["method", "text"], ["score", "real"]], w.links);
  await bulk(db, "review_items", [["record_id", "text"], ["candidates", "jsonb"]], w.reviews);
  await bulk(db, "truth_key", [["record_id", "text"], ["athlete_id", "text"], ["trap", "text"]], w.truth);
  await bulk(db, "stats", [["athlete_id", "text"], ["season", "int"], ["source", "text"], ["games", "int"], ["stat_label", "text"], ["stat_value", "int"]], w.stats);
  await bulk(db, "provider_records", [["first", "text"], ["last", "text"], ["sport", "text"], ["position", "text"], ["height", "int"], ["agent", "text"], ["home_state", "text"]], w.provider);
}

export interface Ctx {
  db: PGlite;
  world: World;
  ready: number;
}

const g = globalThis as unknown as { __tpi?: Promise<Ctx> };

export function getCtx(): Promise<Ctx> {
  if (!g.__tpi) {
    g.__tpi = (async () => {
      const t = Date.now();
      const world = generate();
      const db = new PGlite();
      await load(db, world);
      return { db, world, ready: Date.now() - t };
    })();
    g.__tpi.catch(() => {
      g.__tpi = undefined;
    });
  }
  return g.__tpi;
}

export async function q<T = Record<string, any>>(sql: string, params: unknown[] = []): Promise<T[]> {
  const { db } = await getCtx();
  const res = await db.query<T>(sql, params);
  return res.rows;
}

export async function newDb(): Promise<Ctx> {
  const t = Date.now();
  const world = generate();
  const db = new PGlite();
  await load(db, world);
  return { db, world, ready: Date.now() - t };
}
