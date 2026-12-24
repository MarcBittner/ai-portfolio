import * as fc from "fast-check";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { collect, countOf, streamsOf } from "../src/control/collector.ts";
import { Outbox, type Report } from "../src/gateway/outbox.ts";
import type { CallRecord } from "../src/gateway/handle.ts";
import { freshDatabase } from "./pg.ts";
import { smallOrg } from "./platform.ts";

const record = (i: number): CallRecord => ({ at: Date.now(), key: "sync", agent: "t", epoch: 1, decideUs: 100, refused: [], wouldRefuse: [],
  shape: { id: `s${i % 3}`, operation: "o", kind: "query", document: "{ x }", pairs: [["usage.read", "shop/prod"]] } });

describe("5. reports: lost, twice, late, in the wrong order, store run over", () => {
  let db: Awaited<ReturnType<typeof freshDatabase>>;
  let n = 0;
  const newOrg = async () => { const org = `o${++n}`; await smallOrg(db.app, org); return org; };
  const stored = async (org: string) => (await db.owner.query("select count(*)::int as n, count(distinct n)::int as d from live_call where org = $1", [org])).rows[0];
  const hourly = async (org: string) => (await db.owner.query("select coalesce(sum(calls),0)::int as n from usage_hourly where org = $1", [org])).rows[0].n;
  beforeAll(async () => { db = await freshDatabase(); });
  afterAll(() => db.drop());
  const report = (org: string, box: Outbox, boot = "b1"): Report => structuredClone({ gateway: "B", boot, org, ...box.next() });

  it("whatever the network does, the count closes and equals what the gateway handled", async () => {
    const step = fc.oneof(
      { weight: 5, arbitrary: fc.record({ t: fc.constant("calls" as const), n: fc.integer({ min: 1, max: 9 }) }) },
      { weight: 5, arbitrary: fc.record({ t: fc.constant("send" as const), arrives: fc.boolean(), answered: fc.boolean(), twice: fc.boolean(), late: fc.boolean() }) },
    );
    await fc.assert(fc.asyncProperty(fc.array(step, { minLength: 1, maxLength: 14 }), fc.integer({ min: 4, max: 40 }), async (steps, max) => {
      const org = await newOrg(), box = new Outbox(max), late: Report[] = [];
      let i = 0;
      const ack = (r: Report) => box.done(r.batches.map((b) => b.no), r.lost.map((l) => l.no));
      for (const s of steps) {
        if (s.t === "calls") { for (let k = 0; k < s.n; k++) box.add(record(i++)); continue; }
        const r = report(org, box);
        if (s.late) { late.unshift(r); continue; }
        if (!s.arrives) continue;
        await collect(db.app, r);
        if (s.twice) await collect(db.app, r);
        if (s.answered) ack(r);
      }
      for (const r of late) await collect(db.app, r);
      while (box.hasNews) { const r = report(org, box); await collect(db.app, r); ack(r); }
      const [stream] = await streamsOf(db.app, org);
      if (!stream) return;
      const c = countOf("B", stream, { boot: "b1", handled: box.handled }), have = await stored(org);
      expect(box.handled).toBe(i);
      expect(c.seen + c.lost).toBe(i);
      expect(c.complete).toBe(true);
      expect(have).toEqual({ n: c.seen, d: c.seen });
      expect(await hourly(org)).toBe(c.seen);
    }), { numRuns: 60 });
  }, 60_000);

  it("while a batch is missing the count is open, and says how many", async () => {
    const org = await newOrg(), box = new Outbox(100);
    for (let i = 0; i < 5; i++) box.add(record(i));
    const first = report(org, box);
    for (let i = 0; i < 3; i++) box.add(record(i));
    const both = report(org, box);
    await collect(db.app, { ...both, batches: [both.batches[1]!] });
    const at = { boot: "b1", handled: 8 };
    expect(countOf("B", (await streamsOf(db.app, org))[0], at)).toMatchObject({ missing: 5, complete: false, why: "Gateway B handled 5 calls we have not seen." });
    await collect(db.app, first);
    expect(countOf("B", (await streamsOf(db.app, org))[0], at)).toMatchObject({ missing: 0, complete: true });
  });

  it("a store that ran over names the lost range, and the watching starts again", async () => {
    const org = await newOrg(), box = new Outbox(6);
    await db.app.query("update rollout set watch_from = now() - interval '1 hour', watched_ms = 90000 where org = $1", [org]);
    for (let i = 0; i < 4; i++) box.add(record(i));
    box.next();
    for (let i = 0; i < 4; i++) box.add(record(i));
    await collect(db.app, report(org, box));
    expect((await db.owner.query("select detail from event where org = $1 and kind = 'reports lost'", [org])).rows).toEqual([{ detail: { gateway: "B", from: 1, to: 4 } }]);
    const { rows: [r] } = await db.owner.query("select watched_ms, watch_from > now() - interval '5 seconds' as again from rollout where org = $1", [org]);
    expect(r).toEqual({ watched_ms: 0, again: true });
    expect(countOf("B", (await streamsOf(db.app, org))[0], { boot: "b1", handled: 8 })).toMatchObject({ seen: 4, lost: 4, complete: true });
  });

  it("silence is not completeness, and neither is a gateway that does not answer", async () => {
    const s = { gateway: "B", boot: "b1", handled: 3, received: 3, lost: 0, quietMs: 15_001 };
    expect(countOf("B", s, { boot: "b1", handled: 3 }).why).toMatch(/no report for 15 seconds/);
    expect(countOf("B", { ...s, quietMs: 14_000 }, { boot: "b1", handled: 3 }).complete).toBe(true);
    expect(countOf("B", { ...s, quietMs: 1 }, null).why).toMatch(/does not answer/);
  });

  it("a gateway that started again without a goodbye leaves an unknown end", async () => {
    const org = await newOrg(), box = new Outbox(100);
    box.add(record(1));
    await collect(db.app, report(org, box));
    await collect(db.app, report(org, new Outbox(100), "b2"));
    expect((await db.owner.query("select detail from event where org = $1", [org])).rows).toEqual([{ detail: { gateway: "B", from: 2, to: null } }]);
  });
});
