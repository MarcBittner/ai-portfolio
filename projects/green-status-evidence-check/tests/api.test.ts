import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../src/server.js";

const server = createApp("web");
let url = "";
beforeAll(() => new Promise<void>((done) => server.listen(0, () => {
  url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  done();
})));
afterAll(() => { server.close(); });

const send = (path: string, body: string) => fetch(url + path, { method: "POST", body });
const post = (path: string, body: unknown = {}) => send(path, JSON.stringify(body));
const cuts = { changes: ["district-report", "report-export"] };

describe("api", () => {
  it("answers health", async () => { expect((await fetch(url + "/health")).status).toBe(200); });
  it("answers from the plan it is sent, so one visitor's cut never reaches another", async () => {
    const mine = await (await post("/api/review", { plans: { assessment: cuts } })).json();
    expect(mine.rows[0]).toMatchObject({ verdict: "on_track", asReported: { verdict: "miss" } });
    const theirs = await (await post("/api/review")).json();
    expect(theirs.rows[0]).toMatchObject({ verdict: "miss", changes: [] });
  });
  it("finds the cut for the plan it is sent", async () => {
    const d = await (await post("/api/milestones/assessment/cut", { platformSlipped: true })).json();
    expect(d.changes).toEqual(["adaptive", "report-export"]);
    expect(d.platformSlipped).toBe(true);
  });
  it("refuses a plan that breaks the cut rules", async () => {
    expect((await post("/api/milestones/assessment", { changes: ["screen-reader"] })).status).toBe(422);
    expect((await post("/api/milestones/assessment", { changes: ["district-report"] })).status).toBe(409);
    expect((await post("/api/milestones/courses", { platformSlipped: true })).status).toBe(409);
    expect((await post("/api/review", { plans: { assessment: { changes: ["consent"] } } })).status).toBe(422);
  });
  it("rejects bad input without a 500", async () => {
    expect((await post("/api/milestones/none")).status).toBe(404);
    for (const body of ["", "{", "[]", "null", '{"changes":"x"}', '{"changes":[1]}', '{"platformSlipped":"yes"}', `{"changes":["${"x".repeat(100_000)}"]}`]) {
      expect((await send("/api/milestones/assessment", body)).status, body.slice(0, 30)).toBe(422);
    }
    for (const plans of ['"x"', '{"assessment":null}', '{"none":{}}']) {
      expect((await send("/api/review", `{"plans":${plans}}`)).status, plans).toBe(422);
    }
  });
  it("shows the app, not raw JSON, at an unknown page address", async () => {
    const res = await fetch(url + "/no-such-page");
    expect(res.headers.get("content-type")).toMatch(/html/);
  });
  it("does not serve files outside the web folder", async () => {
    expect((await fetch(url + "/..%2f..%2fpackage.json")).status).toBe(404);
  });
});
