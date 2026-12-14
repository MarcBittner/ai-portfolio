import { beforeAll, expect, test } from "bun:test";
import { parseRange, renderStem, toWav } from "../src/audio.ts";
import { price } from "../src/cost.ts";
import { openDb, type Db } from "../src/db.ts";
import { costSummary, jobView, runJob, submit } from "../src/pipeline.ts";

let db: Db;
beforeAll(async () => {
  db = (await openDb()).db;
});

test("price is exact integer micro-dollars", () => {
  expect(price("gpu", 8)).toBe(2480);
  expect(price("r2_put", 4)).toBe(18);
  expect(price("egress", 5e9)).toBe(0);
});

test("wav header and size", () => {
  const wav = toWav(renderStem("drums", 120, 1, 2));
  expect(String.fromCharCode(...wav.slice(0, 4))).toBe("RIFF");
  expect(wav.length).toBe(44 + 22050 * 2);
});

test("range parsing", () => {
  expect(parseRange(undefined, 100)).toBeNull();
  expect(parseRange("bytes=0-9", 100)).toEqual({ start: 0, end: 9 });
  expect(parseRange("bytes=90-", 100)).toEqual({ start: 90, end: 99 });
  expect(parseRange("bytes=-10", 100)).toEqual({ start: 90, end: 99 });
  expect(parseRange("bytes=200-300", 100)).toBe("bad");
  expect(parseRange("items=1-2", 100)).toBe("bad");
});

test("same idempotency key returns the same job", async () => {
  const a = await submit(db, { trackId: "night-drive", op: "preview", idemKey: "k1", flaky: false });
  const b = await submit(db, { trackId: "night-drive", op: "preview", idemKey: "k1", flaky: false });
  expect(a.replayed).toBe(false);
  expect(b.replayed).toBe(true);
  expect(b.job.id).toBe(a.job.id);
});

test("a lost GPU worker retries without double-billing finished steps", async () => {
  const { job } = await submit(db, { trackId: "glass-hats", op: "separate", idemKey: "k2", flaky: true });
  await runJob(db, job.id);
  const view = (await jobView(db, job.id))!;
  expect(view.status).toBe("done");
  expect(view.attempts).toBe(2);
  expect(view.ledger.filter((l) => l.kind === "gpu").map((l) => l.ref).sort()).toEqual(["attempt-2", "lost-attempt-1"]);
  expect(view.ledger.filter((l) => l.kind === "queue").length).toBe(2);
});

test("re-running a finished job adds no cost lines", async () => {
  const { job } = await submit(db, { trackId: "basement-loop", op: "separate", idemKey: "k3", flaky: false });
  await runJob(db, job.id);
  const before = (await jobView(db, job.id))!.totalMicroUsd;
  await runJob(db, job.id);
  expect((await jobView(db, job.id))!.totalMicroUsd).toBe(before);
  expect((await costSummary(db)).completedJobs).toBeGreaterThanOrEqual(2);
});
