import { afterEach, expect } from "bun:test";
import type { Db } from "../src/pipeline/db.ts";
import { nightState } from "../src/pipeline/night.ts";
import { type Writer, httpWriter } from "../src/pipeline/writer.ts";
import { work } from "../src/run/worker.ts";
import { freshDb, until, writerServer } from "./db.ts";

/** A database and a writer endpoint for one test. Call it at the top of a test file. */
export function perTest() {
  let cleanup: (() => unknown)[] = [];
  afterEach(async () => { for (const f of cleanup.reverse()) await f(); cleanup = []; });
  return { later: (f: () => unknown) => cleanup.push(f), setup: async (waitMs = 3) => {
  const { db, url, drop } = await freshDb();
  cleanup.push(drop);
  const server = writerServer(db, waitMs);
  cleanup.push(server.stop);
  return { db, url, writer: httpWriter(server.url), writerUrl: server.url };
  } };
}
/** So slow that no reserve lesson falls due while a test about something else is still running. */
export const SLOW_CLOCK = 60;

/** Runs a night and moves its clock by hand, each time all work of that minute is done. A slow machine cannot make a lesson late. */
export async function runNightByHand(db: Db, writer: Writer, minutes: number) {
  const stop = new AbortController();
  const w = work(db, writer, { signal: stop.signal, pid: 1 });
  const quiet = async () => (await db.query(`select n.finished_at is not null or (n.refusals >= 5 and n.ask_again_at > night_clock()
    and not exists (select from step where name = 'place_reserve' and status in ('ready', 'running') and not_before <= night_clock())) as quiet from night n`)).rows[0].quiet as boolean;
  try {
    while (!(await nightState(db))!.finished) {
      await until(quiet, 60_000, "the work of this minute");
      await db.query("update night set clock_start = clock_start + $1 * interval '1 minute' where finished_at is null", [minutes]);
    }
  } finally { stop.abort(); await w; }
  return (await nightState(db))!;
}
/** Runs a worker inside this process until the night is over. */
export async function runNight(db: Db, writer: Writer, ms = 60_000) {
  const stop = new AbortController();
  const w = work(db, writer, { signal: stop.signal, pid: 1 });
  try { await until(async () => (await nightState(db))!.finished, ms, "the night to end"); } finally { stop.abort(); await w; }
  return (await nightState(db))!;
}
export const everyChildHasAProvedLesson = async (db: Db) => {
  const { rows } = await db.query(`select count(*) filter (where l.status = 'published' and p.verdict = 'passed') as ok, count(*) filter (where l.published_at < l.due_at) as in_time
    from lesson l left join lateral (select verdict from proof where text_hash = l.text_hash order by id desc limit 1) p on true`);
  expect(rows[0]).toEqual({ ok: 40, in_time: 40 });
};
