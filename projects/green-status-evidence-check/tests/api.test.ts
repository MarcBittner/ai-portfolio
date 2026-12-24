import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../src/server.js";

const server = createApp("dist/web");
let url = "";
beforeAll(() => new Promise<void>((done) => server.listen(0, () => {
  url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  done();
})));
afterAll(() => { server.close(); });

const post = (path: string, body?: unknown) =>
  fetch(url + path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

describe("api", () => {
  it("answers health", async () => { expect((await fetch(url + "/health")).status).toBe(200); });
  it("keeps the plan until reset", async () => {
    await post("/api/reset");
    expect((await post("/api/milestones/assessment/plan", { changes: ["screen-reader"] })).status).toBe(422);
    const applied = await (await post("/api/milestones/assessment/plan", { changes: ["district-report", "report-export"] })).json();
    expect(applied.changes).toHaveLength(2);
    await post("/api/reset");
    expect((await (await fetch(url + "/api/milestones/assessment")).json()).changes).toEqual([]);
  });
  it("rejects bad input without a 500", async () => {
    expect((await fetch(url + "/api/milestones/none")).status).toBe(404);
    expect((await fetch(url + "/api/milestones/assessment/plan", { method: "POST", body: "{" })).status).toBe(422);
    expect((await post("/api/milestones/assessment/plan", { changes: "x" })).status).toBe(422);
  });
  it("does not serve files outside the web folder", async () => {
    expect((await fetch(url + "/..%2f..%2fpackage.json")).status).toBe(404);
  });
});
