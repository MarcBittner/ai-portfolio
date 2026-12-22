import pg from "pg";
import { HISTORY, IDEAS } from "./seed.js";
import type { Draft, Idea, Stat, Version } from "./shared.js";

export const SCHEMA = `
CREATE TABLE IF NOT EXISTS drafts (
  id serial PRIMARY KEY, listing_id text NOT NULL, channel text NOT NULL, version text NOT NULL CHECK (version IN ('v1','v2')),
  copy jsonb NOT NULL, checks jsonb NOT NULL, steps jsonb NOT NULL, writer text NOT NULL, first_pass boolean NOT NULL,
  status text NOT NULL DEFAULT 'review' CHECK (status IN ('review','approved','edited','rejected')),
  reason text NOT NULL DEFAULT '', history boolean NOT NULL DEFAULT false, created timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS ideas (
  id serial PRIMARY KEY, title text NOT NULL, evidence text NOT NULL,
  status text NOT NULL DEFAULT 'Undecided', note text NOT NULL DEFAULT ''
);`;

export async function seed(pool: pg.Pool) {
  await pool.query(SCHEMA);
  await pool.query("TRUNCATE drafts, ideas RESTART IDENTITY");
  for (const [version, status, reason, firstPass, count] of HISTORY) {
    await pool.query(
      `INSERT INTO drafts (listing_id, channel, version, copy, checks, steps, writer, first_pass, status, reason, history)
       SELECT 'alder','social',$1,'{}','[]','[]','invented history',$2,$3,$4,true FROM generate_series(1,$5::int)`,
      [version, firstPass, status, reason, count],
    );
  }
  for (const i of IDEAS) await pool.query("INSERT INTO ideas (title, evidence) VALUES ($1,$2)", [i.title, i.evidence]);
}

export async function drafts(pool: pg.Pool, id?: number): Promise<Omit<Draft, "address" | "agent">[]> {
  const { rows } = await pool.query(
    `SELECT id, listing_id AS "listingId", channel, version, copy, checks, steps, writer, status, reason
     FROM drafts WHERE NOT history AND ($1::int IS NULL OR id = $1) ORDER BY id DESC LIMIT 20`,
    [id ?? null],
  );
  return rows;
}

export async function stats(pool: pg.Pool) {
  const versions = await pool.query<Stat>(
    `SELECT version, count(*)::int AS drafted, count(*) FILTER (WHERE first_pass)::int AS "firstPass",
       count(*) FILTER (WHERE status='approved')::int AS "asWritten", count(*) FILTER (WHERE status='edited')::int AS edited,
       count(*) FILTER (WHERE status='rejected')::int AS rejected, count(*) FILTER (WHERE status='review')::int AS waiting
     FROM drafts GROUP BY version ORDER BY version`,
  );
  const reasons = await pool.query<{ version: Version; reason: string; count: number }>(
    `SELECT version, reason, count(*)::int AS count FROM drafts WHERE status='rejected' GROUP BY version, reason ORDER BY count DESC, reason`,
  );
  const ideas = await pool.query<Idea>("SELECT id, title, evidence, status, note FROM ideas ORDER BY id");
  return { versions: versions.rows, reasons: reasons.rows, ideas: ideas.rows };
}
