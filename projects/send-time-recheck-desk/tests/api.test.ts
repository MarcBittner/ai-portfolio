import type { Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../src/server/app.js";

let server: Server;
let base: string;
beforeAll(async () => {
  server = createApp("dist/web", {}).listen(0);
  await new Promise((done) => server.once("listening", done));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => { server.close(); });
const post = (path: string) => fetch(base + path, { method: "POST" });

describe("http", () => {
  it("answers 424 for the provider timeout, 409 for an unsafe resend, then recovers", async () => {
    const lost = await post("/api/send");
    expect(lost.status).toBe(424);
    expect((await lost.json()).view.phase).toBe("unconfirmed");
    expect((await post("/api/send")).status).toBe(409);
    expect((await post("/api/draft")).status).toBe(409);
    expect((await (await post("/api/retry")).json()).counts.delivered).toBe(7);
    const metrics = await (await fetch(`${base}/metrics`)).text();
    expect(metrics).toContain("campaign_provider_timeouts 1");
    expect(metrics).toContain("campaign_provider_accepted 3");
    expect(metrics).toContain("campaign_confirmed_by_lookup 4");
  });
});
