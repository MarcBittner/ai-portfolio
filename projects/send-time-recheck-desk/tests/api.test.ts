import type { Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { MAX_VISITORS, createApp } from "../src/server/app.js";

let server: Server;
let base: string;
beforeAll(async () => {
  server = createApp("dist/web", {}).listen(0);
  await new Promise((done) => server.once("listening", done));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => { server.close(); });
const post = (path: string, visitor?: string) =>
  fetch(base + path, { method: "POST", headers: visitor ? { "x-visitor": visitor } : {} });
const phase = async (visitor: string) =>
  (await (await fetch(`${base}/api/campaign`, { headers: { "x-visitor": visitor } })).json()).phase;

describe("http", () => {
  it("answers 424 for the provider timeout, 409 for an unsafe resend, then recovers", async () => {
    const lost = await post("/api/send");
    expect(lost.status).toBe(424);
    expect((await lost.json()).view.phase).toBe("unconfirmed");
    expect((await post("/api/send")).status).toBe(409);
    expect((await post("/api/draft")).status).toBe(409);
    expect((await (await post("/api/retry")).json()).counts.accepted).toBe(7);
    const metrics = await (await fetch(`${base}/metrics`)).text();
    expect(metrics).toContain("campaign_provider_timeouts 1");
    expect(metrics).toContain("campaign_accepted_with_receipt 3");
    expect(metrics).toContain("campaign_confirmed_by_lookup 4");
  });

  it("gives each visitor their own campaign, and /metrics the totals of all", async () => {
    await post("/api/send", "visitor-a");
    expect(await phase("visitor-a")).toBe("unconfirmed");
    expect(await phase("visitor-b")).toBe("queued");
    await post("/api/reset", "visitor-b");
    expect(await phase("visitor-a")).toBe("unconfirmed");
    expect(await (await fetch(`${base}/metrics`)).text()).toContain("campaign_provider_timeouts 2");
  });

  it("forgets the longest unused visitor when the table is full", async () => {
    await post("/api/send", "visitor-old");
    for (let i = 0; i < MAX_VISITORS; i++) await phase(`visitor-n${i}`);
    expect(await phase("visitor-old")).toBe("queued");
    const res = await post("/api/retry", "visitor-old");
    expect(res.status).toBe(409);
    expect((await res.json()).error).toMatch(/may have started again/);
  });

  it("answers bad addresses without a raw error", async () => {
    const bad = await fetch(`${base}/api/nothing`);
    expect([bad.status, (await bad.json()).error]).toEqual([404, "There is nothing at this address."]);
    const home = await fetch(`${base}/elsewhere`, { redirect: "manual" });
    expect([home.status, home.headers.get("location")]).toEqual([302, "/"]);
  });
});
