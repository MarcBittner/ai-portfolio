import { PrismaClient } from "@prisma/client";
import { afterAll, beforeEach, describe, expect, it } from "vitest";
import * as q from "../src/queue.js";

const opts = { leaseMs: 200, baseBackoffMs: 10 };
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

describe.skipIf(!process.env.DATABASE_URL)("queue on real Postgres", () => {
  const db = new PrismaClient();
  const batch = "testbatch01";
  const get = (visitRef: string) => db.check.findFirstOrThrow({ where: { batch, visitRef } });

  async function drain() {
    for (let i = 0; i < 400; i++) {
      const job = await q.claim(db, "t", opts);
      if (job) await q.process(db, job, opts);
      else if (!(await db.check.count({ where: { status: { in: ["QUEUED", "RETRY_WAIT", "RUNNING"] } } }))) return;
      else await sleep(20);
    }
    throw new Error("queue did not drain");
  }

  beforeEach(async () => {
    await db.check.deleteMany();
  });
  afterAll(() => db.$disconnect());

  it("ignores a replayed file", async () => {
    expect(await q.enqueue(db, batch)).toEqual({ created: 10, duplicates: 0 });
    expect(await q.enqueue(db, batch)).toEqual({ created: 0, duplicates: 10 });
  });

  it("never hands one job to two workers", async () => {
    await q.enqueue(db, batch);
    const jobs = await Promise.all(Array.from({ length: 10 }, (_, i) => q.claim(db, `w${i}`, { ...opts, leaseMs: 60_000 })));
    const ids = jobs.filter(Boolean).map((j) => j!.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids.length).toBeGreaterThan(1);
  });

  it("settles every visit: retries, crash recovery and review", async () => {
    await q.enqueue(db, batch);
    await drain();
    expect(await get("V-1002")).toMatchObject({ status: "VERIFIED", attempts: 3 });
    expect(await get("V-1004")).toMatchObject({ status: "NEEDS_REVIEW", attempts: 4 });
    expect(await get("V-1005")).toMatchObject({ status: "VERIFIED", attempts: 2 });
    expect(await get("V-1009")).toMatchObject({ status: "NEEDS_REVIEW", attempts: 1 });
    expect(await db.check.count({ where: { status: "VERIFIED" } })).toBe(4);
    expect(await db.check.count({ where: { status: "NEEDS_REVIEW" } })).toBe(6);
  });

  it("drops the write of a worker that lost its lease", async () => {
    await q.enqueue(db, batch);
    const stale = (await q.claim(db, "slow", opts))!;
    await sleep(300);
    const fresh = (await q.claim(db, "fast", opts))!;
    expect(fresh.id).toBe(stale.id);
    expect(await q.settle(db, stale, { status: "VERIFIED", detail: "late" })).toBe(false);
    expect(await q.settle(db, fresh, { status: "VERIFIED", detail: "ok" })).toBe(true);
  });

  it("needs a note to approve, decides once, and retry clears an outage", async () => {
    await q.enqueue(db, batch);
    await drain();
    const referral = await get("V-1003");
    expect((await q.decide(db, batch, referral.id, "approve", "")).ok).toBe(false);
    expect((await q.decide(db, "otherbatch", referral.id, "approve", "referral on file")).ok).toBe(false);
    expect((await q.decide(db, batch, referral.id, "approve", "referral on file")).ok).toBe(true);
    expect((await q.decide(db, batch, referral.id, "self_pay", "")).ok).toBe(false);
    const outage = await get("V-1004");
    await q.decide(db, batch, outage.id, "retry", "");
    await drain();
    expect(await get("V-1004")).toMatchObject({ status: "VERIFIED", attempts: 1 });
  });
});
