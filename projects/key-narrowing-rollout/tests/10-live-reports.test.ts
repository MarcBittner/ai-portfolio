import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { until } from "./platform.ts";
import { processes, START_MS } from "./processes.ts";

describe("watching live calls while reports are lost, against the real processes", () => {
  let p: Awaited<ReturnType<typeof processes>>, beat: NodeJS.Timeout;
  beforeAll(async () => { p = await processes(); await p.api("/api/state"); beat = setInterval(() => void p.api("/api/state").catch(() => {}), 1000); }, START_MS);
  afterAll(() => { clearInterval(beat); return p.stop(); });

  it("a list of names is out of date with the next call; a beginning is not", async () => {
    expect((await p.api("/api/keys/preview-bot/watch", {})).status).toBe(200);
    const would = await until(async () => { const k = await p.key("preview-bot"); return k.watching.wouldRefuse > 0 && k; }, 15_000, "a refused preview");
    expect(would.watching.examples[0].pairs[0][1]).toMatch(/^shop\/pr-4\d\d$/);
    expect(would.whyNot.join(" ")).toMatch(/would have refused/);
    await p.api("/api/keys/preview-bot/answer", { prefix: "shop/pr-" });
    const after = await until(async () => { const k = await p.key("preview-bot"); return k.watching.calls > 1 && k; }, 20_000, "calls with the new rule");
    expect(after.watching.wouldRefuse).toBe(0);
  }, 60_000);

  it("no switch while calls are missing; a store that ran over names the range and the watching starts again", async () => {
    await p.api("/api/keys/nightly-sync/watch", {});
    await until(async () => (await p.key("nightly-sync")).watching.ms > 5000, 15_000, "some watching");
    await p.api("/api/gateways/B/reports", { paused: true });
    await until(async () => (await p.key("nightly-sync")).whyNot.some((w: string) => /Gateway B handled \d+ calls? we have not seen/.test(w)), 20_000, "a gap");
    expect((await p.api("/api/state")).body.counts.map((c: any) => c.paused)).toEqual([false, true]);
    const no = await p.api("/api/keys/nightly-sync/narrow", {});
    expect(no.status).toBe(409);
    expect(no.body.error).toMatch(/Gateway B handled \d+ calls? we have not seen/);
    // The store holds 20 calls here, so it runs over within seconds.
    await until(async () => (await p.api("/api/state")).body.counts[1].missing > 25, 30_000, "a full store");
    await p.api("/api/gateways/B/reports", { paused: false });
    const lost = await until(async () => (await p.api("/api/state")).body.events.find((e: any) => e.kind === "reports lost"), 5000, "the lost range");
    expect(lost.detail).toMatchObject({ gateway: "B" });
    const k = await p.key("nightly-sync");
    expect(k.watching.ms).toBeLessThan(5000);
    await until(async () => (await p.api("/api/state")).body.counts.every((c: any) => c.complete), 5000, "the count closes");
    expect((await p.api("/api/state")).body.counts.map((c: any) => c.paused)).toEqual([false, false]);
  }, 90_000);
});
