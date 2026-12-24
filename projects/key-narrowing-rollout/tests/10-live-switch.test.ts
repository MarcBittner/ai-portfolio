import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { until } from "./platform.ts";
import { processes, START_MS } from "./processes.ts";

describe("switching a key and letting it go back, against the real processes", () => {
  let p: Awaited<ReturnType<typeof processes>>, beat: NodeJS.Timeout;
  beforeAll(async () => { p = await processes(); await p.api("/api/state"); beat = setInterval(() => void p.api("/api/state").catch(() => {}), 1000); }, START_MS);
  afterAll(() => { clearInterval(beat); return p.stop(); });

  it("one call fails, nothing is written, the key is back at both gateways, the next call works", async () => {
    await p.api("/api/keys/nightly-sync/watch", {});
    expect((await p.api("/api/keys/nightly-sync/narrow", {})).status).toBe(409);
    await until(async () => (await p.key("nightly-sync")).whyNot.length === 0, 45_000, "nothing stops the switch");
    expect((await p.api("/api/keys/nightly-sync/narrow", {})).status).toBe(200);
    const caller = async () => (await p.api("/api/state")).body.callers["nightly-sync/1.8"];
    await until(async () => (await caller()).via === "token", 15_000, "the caller uses a token");
    expect((await caller()).failed).toBe(0);
    await p.api("/api/job", {});
    const back = await until(async () => (await p.api("/api/state")).body.events.find((e: any) => e.kind === "went back" && e.detail.everywhereAt), 15_000, "going back");
    expect(back.detail.refusals).toMatchObject([{ pair: ["schema.publish", "shop/prod/search"], line: 4 }]);
    expect(back.detail.everywhereAt - back.detail.refusedAt).toBeLessThan(3000);
    expect(back.detail.parts.find((x: any) => x.resource === "shop/prod/search").version).toBe(1);
    await until(async () => (await p.db.owner.query("select version from part where org = $1 and environment = 'prod' and name = 'search'", [p.org()])).rows[0].version > 1, 15_000, "the next call works");
    expect((await caller()).failed).toBe(1);
    expect((await p.key("nightly-sync")).state).toBe("went back");

    expect((await p.api("/api/keys/nightly-sync/answer", { addRefused: true })).status).toBe(200);
    const again = await until(async () => { const k = await p.key("nightly-sync"); return k.watching.calls > 1 && k; }, 15_000, "watching again");
    expect(again.watching.wouldRefuse).toBe(0);
  }, 120_000);
});
