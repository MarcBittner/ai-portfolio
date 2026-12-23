import pg from "pg";
import { sampleEvents, sampleSlices, type SiteEvent, type Slice } from "./rules.ts";

export const pool = new pg.Pool(process.env.DATABASE_URL ? { connectionString: process.env.DATABASE_URL, max: 5 } : { max: 5 });

const SCHEMA = `
  create table if not exists site_events (seq serial primary key, body jsonb not null);
  create table if not exists slices (position int primary key, body jsonb not null);
  create table if not exists decisions (seq serial primary key, entry text not null);
`;

const FIRST_DECISIONS = [
  "Take the site's scheduling feed as the source of truth for visit days. Retyping stays as the fallback.",
  "Rebuild the study view by replaying every event. A shortcut on purpose: fine for four sites, to be paid down before forty.",
];

export async function reset(): Promise<void> {
  const c = await pool.connect();
  try {
    await c.query("begin");
    await c.query("select pg_advisory_xact_lock(1)");
    await c.query("truncate site_events, slices, decisions restart identity");
    await c.query("insert into site_events (body) select value from jsonb_array_elements($1::jsonb)", [JSON.stringify(sampleEvents())]);
    for (const [i, s] of sampleSlices().entries()) await c.query("insert into slices values ($1, $2)", [i, JSON.stringify(s)]);
    for (const d of FIRST_DECISIONS) await c.query("insert into decisions (entry) values ($1)", [d]);
    await c.query("commit");
  } catch (e) {
    await c.query("rollback");
    throw e;
  } finally {
    c.release();
  }
}

export async function init(): Promise<void> {
  await pool.query(SCHEMA);
  const { rows } = await pool.query("select count(*)::int as n from slices");
  if (rows[0].n === 0) await reset();
}

export async function load(q: pg.Pool | pg.PoolClient = pool) {
  const events = await q.query("select body from site_events order by seq");
  const slices = await q.query("select body from slices order by position");
  const decisions = await q.query("select entry from decisions order by seq desc");
  return {
    events: events.rows.map((r) => r.body as SiteEvent),
    slices: slices.rows.map((r) => r.body as Slice),
    decisions: decisions.rows.map((r) => r.entry as string),
  };
}
