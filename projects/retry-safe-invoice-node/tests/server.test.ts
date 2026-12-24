import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { startApp, type App } from "../src/server.js";

let app: App;
let base: string;
beforeAll(async () => {
  app = await startApp({ port: 0, timeoutMs: 200, slowMs: 600 });
  base = `http://127.0.0.1:${(app.server.address() as AddressInfo).port}`;
});
afterAll(() => app.close());

const post = async (path: string, body?: unknown) => {
  const r = await fetch(base + path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
  return { status: r.status, body: (await r.json()) as any };
};

describe("api", () => {
  it("answers health", async () => expect((await fetch(base + "/health")).status).toBe(200));
  it("refuses a note for an unsafe run, a bad replay and an unknown setting", async () => {
    const run = await post("/api/runs", { idempotencyKey: "none", onTimeout: "retry", retryWait: "immediate", onFailure: "drop" });
    expect(run.status).toBe(201);
    expect((await post(`/api/runs/${run.body.id}/note`)).status).toBe(409);
    expect((await post(`/api/runs/${run.body.id}/replay`, { orderId: "SO-1001" })).status).toBe(409);
    expect((await post("/api/runs", { idempotencyKey: "nope" })).status).toBe(422);
  });
  it("answers 422 for a replay that fails again and forgets the run on reset", async () => {
    const run = await post("/api/runs", { idempotencyKey: "orderId", onTimeout: "lookup", retryWait: "retryAfter", onFailure: "errorQueue" });
    const path = `/api/runs/${run.body.id}/replay`;
    expect((await post(path, { orderId: "SO-1005", taxId: "" })).status).toBe(422);
    expect((await post(path, { orderId: "SO-1005", taxId: "US-47-2210" })).status).toBe(200);
    await post("/api/reset", { runId: run.body.id });
    expect((await post(path, { orderId: "SO-1005" })).status).toBe(404);
  });
  it("lets one visitor reset without touching another visitor's run", async () => {
    const hardened = { idempotencyKey: "orderId", onTimeout: "lookup", retryWait: "retryAfter", onFailure: "errorQueue" };
    const mine = await post("/api/runs", hardened);
    const theirs = post("/api/runs", hardened); // still running when the reset arrives
    await new Promise((done) => setTimeout(done, 300));
    await post("/api/reset", { runId: mine.body.id });
    const run = await theirs;
    expect(run.body.verdict).toBe("parked");
    expect((await post(`/api/runs/${run.body.id}/replay`, { orderId: "SO-1005", taxId: "US-47-2210" })).status).toBe(200);
    expect((await post(`/api/runs/${mine.body.id}/replay`, { orderId: "SO-1005" })).status).toBe(404);
  });
  it("answers an odd path with 404, not a crash", async () => {
    expect((await fetch(base + "//")).status).toBe(404);
  });
});
