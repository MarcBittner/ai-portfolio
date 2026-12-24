import { describe, expect, test } from "bun:test";
import { nightState, resetNight } from "../src/pipeline/night.ts";
import { root, until } from "./db.ts";
import { SLOW_CLOCK, everyChildHasAProvedLesson, perTest } from "./night.ts";

const { setup, later } = perTest();

describe("failures", () => {
  test("SIGKILL in the middle: a new worker carries on and no finished step runs twice", async () => {
    const { db, url, writerUrl } = await setup(60);
    const start = () => Bun.spawn(["bun", `${root}src/run/worker.ts`], { cwd: root, env: { ...process.env, DATABASE_URL: url, WRITER_URL: writerUrl, APP_ROOT: root }, stdout: "ignore", stderr: "inherit" });
    await resetNight(db, { start: true, rate: SLOW_CLOCK });
    const first = start();
    later(() => first.kill("SIGKILL"));
    await until(async () => (await nightState(db))!.ledger.ready >= 12, 60_000, "half of the lessons");
    first.kill("SIGKILL");
    await first.exited;
    const half = (await nightState(db))!;
    expect(half.finished).toBe(false);
    const second = start();
    later(() => second.kill("SIGKILL"));
    await until(async () => (await nightState(db))!.finished, 90_000, "the night to end");
    const s = (await nightState(db))!;
    await everyChildHasAProvedLesson(db);
    expect(s.ledger).toMatchObject({ ready: 39, person: 1, finishedTwice: 0, finishedCalls: 71 });
    expect(s.ledger.lostSteps).toBeGreaterThanOrEqual(1);
    expect(s.ledger.lostSteps).toBeLessThanOrEqual(4);
    expect(s.ledger.calls).toBe(71 + s.ledger.lostCalls);
    expect((await db.query("select count(distinct worker_pid) from ledger")).rows[0].count).toBe(2);
  }, 180_000);
});
