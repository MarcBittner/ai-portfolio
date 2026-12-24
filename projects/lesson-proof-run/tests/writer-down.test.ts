import { describe, expect, test } from "bun:test";
import { nightState, resetNight } from "../src/pipeline/night.ts";
import { work } from "../src/run/worker.ts";
import { until } from "./db.ts";
import { everyChildHasAProvedLesson, perTest, runNightByHand } from "./night.ts";

const { setup } = perTest();

describe("the writer goes down", () => {
  test("the writer is down all night: 40 reserve lessons, each proved, all before the start", async () => {
    const { db, writer } = await setup();
    await resetNight(db, { start: true, writerDown: true, rate: 1 });
    const s = await runNightByHand(db, writer, 5);
    expect(s.ledger).toMatchObject({ reserve: 40, ready: 0, finishedCalls: 0 });
    await everyChildHasAProvedLesson(db);
    const { rows } = await db.query("select min(due_at - published_at) >= interval '20 minutes' as early, max(due_at - published_at) <= interval '30 minutes' as not_too_early from lesson");
    expect(rows[0]).toEqual({ early: true, not_too_early: true });
    // 5 refusals, then one question every 20 minutes until the last child is served: 4:00 to 10:30
    const asked = (await db.query("select extract(epoch from clock_at - (select clock_start from night)) / 60 as m from ledger where outcome = 'refused' order by id")).rows.map((r) => Number(r.m));
    expect(asked.length).toBeGreaterThanOrEqual(12);
    expect(asked.length).toBeLessThanOrEqual(5 + 20);
    for (let i = 5; i < asked.length; i++) expect(asked[i]! - asked[i - 1]!).toBeGreaterThanOrEqual(20);
    expect((await db.query("select count(*) from proof where verdict = 'passed'")).rows[0].count).toBe(40);
  }, 120_000);

  test("the writer comes back: the run finds out by itself and carries on", async () => {
    const { db, writer } = await setup();
    await resetNight(db, { start: true, writerDown: true, rate: 120 });
    const stop = new AbortController();
    const w = work(db, writer, { signal: stop.signal, pid: 1 });
    await until(async () => (await nightState(db))!.writer.paused, 20_000, "the pause");
    await db.query("update night set writer_down = false");
    await until(async () => (await nightState(db))!.finished, 60_000, "the night to end");
    stop.abort();
    await w;
    const s = (await nightState(db))!;
    expect(s.ledger.ready + s.ledger.person).toBe(40);
    expect(s.ledger.refused).toBe(5);
    expect(s.writer.refusals).toBe(0);
  }, 90_000);
});
