import { describe, expect, test } from "bun:test";
import type { Db } from "../src/pipeline/db.ts";
import { familyOf, nightState, resetNight } from "../src/pipeline/night.ts";
import { claim, enqueue, finish } from "../src/pipeline/queue.ts";
import { readAsFamily } from "../src/pipeline/refusals.ts";
import type { Outcome, Step } from "../src/pipeline/steps.ts";
import { children } from "../src/pipeline/stored.ts";
import type { Writer } from "../src/pipeline/writer.ts";
import { SLOW_CLOCK, everyChildHasAProvedLesson, perTest, runNight } from "./night.ts";

const { setup } = perTest();

describe("the queue", () => {
  const nothing: Outcome = { tokens: { in: 0, out: 0 }, store: async () => [] };
  const step = (i: number, due = i): Step => ({ name: "publish", subject: `s${i}`, input: { n: i }, dueAt: new Date(Date.UTC(2026, 2, 3, 12, due)) });
  const open = async (db: Db) => { await resetNight(db, { start: true }); await db.query("truncate step cascade"); };

  test("two workers never take the same step, and the soonest child comes first", async () => {
    const { db } = await setup();
    await open(db);
    await enqueue(db, Array.from({ length: 200 }, (_, i) => step(199 - i)));
    const taken: number[] = [];
    const worker = async (pid: number) => { for (let c; (c = await claim(db, pid, 60_000)); ) { taken.push(c.id); await finish(db, c, nothing); } };
    await Promise.all([worker(1), worker(1), worker(2), worker(2)]);
    expect(taken.length).toBe(200);
    expect(new Set(taken).size).toBe(200);

    await enqueue(db, [step(300, 9), step(301, 5), step(302, 7)]);
    const order = [];
    for (let c; (c = await claim(db, 1, 60_000)); ) order.push(c.subject);
    expect(order).toEqual(["s301", "s302", "s300"]);
  });

  test("the same step for the same input is stored once, and not run again when it is done", async () => {
    const { db } = await setup();
    await open(db);
    await enqueue(db, [step(1), step(1)]);
    const c = (await claim(db, 1, 60_000))!;
    await finish(db, c, nothing);
    await enqueue(db, [step(1)]);
    expect(await claim(db, 1, 60_000)).toBeNull();
  });

  test("an expired lease is taken again, and the late first worker stores nothing", async () => {
    const { db } = await setup();
    await open(db);
    await enqueue(db, [step(1)]);
    const first = (await claim(db, 1, 60_000))!;
    expect(await claim(db, 2, 60_000)).toBeNull();
    await db.query("update step set lease_until = clock_timestamp() - interval '1 second'");
    const second = (await claim(db, 2, 60_000))!;
    expect(second.id).toBe(first.id);
    let stored = 0;
    const count: Outcome = { ...nothing, store: async () => { stored++; return []; } };
    expect(await finish(db, first, count)).toBe(false);
    expect(await finish(db, second, count)).toBe(true);
    expect(stored).toBe(1);
    const { rows } = await db.query("select outcome from ledger order by id");
    expect(rows.map((r) => r.outcome)).toEqual(["lost", "done"]);
  });
});

describe("a whole night", () => {
  test("every child gets a proved lesson, wrong lines are repaired, and cores are shared", async () => {
    const { db, writer } = await setup();
    await resetNight(db, { start: true, rate: SLOW_CLOCK });
    const s = await runNight(db, writer);
    await everyChildHasAProvedLesson(db);
    expect(s.ledger).toMatchObject({ ready: 39, person: 1, reserve: 0, calls: 71, finishedCalls: 71, cores: 20, coreCallsSaved: 20, finishedTwice: 0, lostSteps: 0 });
    expect(s.lessons.filter((l) => l.problem).length).toBe(11);
    expect(s.lessons.find((l) => l.child === 35)).toMatchObject({ state: "person", problem: { verdict: "not_checked" } });

    // one stored repair breaks another line; the second try puts it right
    const { rows } = await db.query("select v.try, p.verdict, v.problem ->> 'id' as line from version v join proof p on p.id = v.proof_id where v.subject = 'multiply-g4' order by v.id");
    expect(rows).toEqual([{ try: 0, verdict: "failed", line: "b2.show" }, { try: 1, verdict: "failed", line: "b2.say" }, { try: 2, verdict: "passed", line: null }]);
    // a repair writes the wrong line only
    const fix = await db.query("select changed, made_by from version where subject = 'child-07' order by id");
    fix.rows[0].changed.sort();
    expect(fix.rows).toEqual([{ changed: ["b1.say", "b2.say", "b3.say", "p1.question", "p2.question"], made_by: "theme" }, { changed: ["b2.say"], made_by: "repair" }]);
    expect((await readAsFamily(db, familyOf(7))).map((l) => l.id)).toEqual(["child-07"]);
  });

  test("a lesson that is still wrong after two repairs gets the reserve lesson", async () => {
    const { db, writer } = await setup();
    await resetNight(db, { start: true, rate: SLOW_CLOCK });
    const stubborn: Writer = (r) => (r.kind === "repair" && r.subject === "child-07" ? Promise.resolve({ data: { lines: { "b2.say": "Six times eight is forty-four." } }, tokens: { in: 1, out: 1 } }) : writer(r));
    const s = await runNight(db, stubborn);
    expect(s.lessons.find((l) => l.child === 7)).toMatchObject({ state: "reserve", note: "Still wrong after two repairs" });
    expect((await db.query("select count(*) from version where subject = 'child-07' and made_by = 'repair'")).rows[0].count).toBe(2);
    await everyChildHasAProvedLesson(db);
  });

  test("a repair that rewrites other lines, or an answer that is not a lesson, does no harm", async () => {
    const { db, writer } = await setup();
    await resetNight(db, { start: true, rate: SLOW_CLOCK });
    let broken = 0;
    const odd: Writer = async (r) => {
      if (r.kind === "theme" && r.child === 19 && broken++ < 2) return { data: "sorry", tokens: { in: 1, out: 1 } };
      const a = await writer(r);
      if (r.kind === "repair" && r.subject === "child-07") (a.data as { lines: Record<string, string> }).lines["p1.answer"] = "1 m²";
      return a;
    };
    const s = await runNight(db, odd);
    expect(s.ledger.ready).toBe(39);
    expect((await db.query("select body from lesson where id = 'child-07'")).rows[0].body).toContain('"answer":"63 m²"');
    expect((await db.query("select count(*) from ledger where outcome = 'failed'")).rows[0].count).toBe(2);
  });
});

test("the sample starts at the times it says", async () => {
  const { db } = await setup();
  await resetNight(db, { start: false });
  const s = (await nightState(db))!;
  expect(s.clock).toBe("4:00");
  expect(s.lessons.length).toBe(children().length);
  expect(s.lessons.find((l) => l.child === 7)).toMatchObject({ start: "7:00", startsOnClock: "7:00", state: "waiting" });
  expect(s.lessons.find((l) => l.child === 8)).toMatchObject({ start: "7:00", startsOnClock: "10:00" });
});
