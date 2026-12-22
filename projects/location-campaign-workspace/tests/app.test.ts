import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import type { FastifyInstance } from "fastify";
import { buildApp } from "../src/server/app.js";
import { ask, planWithRules } from "../src/server/ask.js";
import { openDb } from "../src/server/db.js";
import { bucket, interval } from "../src/server/measure.js";

let app: FastifyInstance;
beforeAll(() => void (app = buildApp("")));
afterAll(() => app.close());

const post = async (url: string, payload: object) => {
  const res = await app.inject({ method: "POST", url, payload });
  return { status: res.statusCode, body: res.json() };
};
const spec = { placeIds: ["c1", "c2", "c3"], minVisits: 1, excludeOwnVisitors: true };

describe("one visit definition", () => {
  it("gives different counts per legacy rule and the shared rule on the table", async () => {
    const { places, comparison } = (await app.inject("/api/places")).json();
    const visits = Object.fromEntries(comparison.map((c: { rule: { id: string }; visits: number }) => [c.rule.id, c.visits]));
    expect(new Set(Object.values(visits)).size).toBe(4);
    expect(places.reduce((n: number, p: { visits: number }) => n + p.visits, 0)).toBe(visits.workspace);
    expect(visits["raw-ping"]).toBeGreaterThan(visits.workspace);
  });
});

describe("audiences and campaigns", () => {
  it("narrows an audience as the filters tighten", async () => {
    const all = (await post("/api/audiences/preview", { ...spec, excludeOwnVisitors: false })).body.devices;
    const fresh = (await post("/api/audiences/preview", spec)).body.devices;
    const repeat = (await post("/api/audiences/preview", { ...spec, minVisits: 3 })).body.devices;
    expect(fresh).toBeLessThan(all);
    expect(repeat).toBeLessThan(fresh);
    expect(repeat).toBeGreaterThan(0);
  });

  it("splits every member into exposed or holdout and reports a supported lift", async () => {
    const audience = (await post("/api/audiences", { name: "Regulars", spec })).body;
    const run = () => post("/api/campaigns", { audienceId: audience.id, name: "Offer", budget: 6000, holdoutPercent: 20 });
    const { status, body } = await run();
    expect(status).toBe(201);
    expect(body.exposed.devices + body.holdout.devices).toBe(audience.devices);
    expect(body.verdict).toBe("lift");
    expect(body.low).toBeGreaterThan(0);
    expect(body.costPerIncrementalVisitor).toBeCloseTo(6000 / body.incrementalVisitors);
  });

  it("withholds cost per visitor when the group is too small or the lift unclear", async () => {
    const tiny = (await post("/api/audiences", { name: "Tiny", spec: { placeIds: ["c3"], minVisits: 9, excludeOwnVisitors: true } })).body;
    const small = (await post("/api/campaigns", { audienceId: tiny.id, name: "Offer", budget: 8000, holdoutPercent: 20 })).body;
    expect(small.verdict).toBe("too-small");
    const audience = (await post("/api/audiences", { name: "Regulars", spec })).body;
    const weak = (await post("/api/campaigns", { audienceId: audience.id, name: "Offer", budget: 100, holdoutPercent: 20 })).body;
    expect(weak.verdict).toBe("no-clear-lift");
    expect(weak.costPerIncrementalVisitor).toBeNull();
  });

  it("keeps the holdout split stable and the interval centred", () => {
    expect(bucket("cmp-1", 42)).toBe(bucket("cmp-1", 42));
    const i = interval(150, 1000, 100, 1000);
    expect((i.low + i.high) / 2).toBeCloseTo(0.05);
  });

  it("rejects bad input", async () => {
    expect((await post("/api/audiences/preview", { ...spec, placeIds: [] })).status).toBe(400);
    expect((await post("/api/audiences/preview", { ...spec, placeIds: ["x') OR 1=1 --"] })).body.devices).toBe(0);
    expect((await post("/api/campaigns", { audienceId: "nope", name: "n", budget: 500, holdoutPercent: 20 })).status).toBe(404);
  });
});

describe("questions", () => {
  const places = [
    { id: "y1", name: "Harbor Burger, Riverside", brand: "yours", area: "Riverside" },
    { id: "c2", name: "Patty Yard, Old Town", brand: "competitor", area: "Old Town" },
  ];

  it("turns a question into a checked query", () => {
    expect(planWithRules("Who visited competitors at least twice but not Harbor Burger?", places)).toEqual({ placeIds: ["c2"], minVisits: 2, excludeOwnVisitors: true });
    expect(planWithRules("Who went to Patty Yard in Old Town?", places)).toEqual({ placeIds: ["c2"], minVisits: 1, excludeOwnVisitors: false });
  });

  it("uses a model query only when it names real places, and never for other questions", async () => {
    let reply = '{"placeIds":["c3"],"minVisits":1,"excludeOwnVisitors":false}';
    const fake = vi.fn(async () => new Response(JSON.stringify({ choices: [{ message: { content: reply } }] })));
    vi.stubGlobal("fetch", fake);
    const db = openDb();
    const question = "Who stopped at the burger spot near the airport?";
    expect(await ask(db, question, "http://model.test")).toMatchObject({ understood: true, plannedBy: "model" });
    reply = '{"placeIds":["made-up"],"minVisits":1,"excludeOwnVisitors":false}';
    expect(await ask(db, question, "http://model.test")).toMatchObject({ understood: false, query: null });
    await ask(db, "What will sales be next month?", "http://model.test");
    expect(fake).toHaveBeenCalledTimes(2);
    vi.unstubAllGlobals();
  });

  it("refuses what visit data cannot answer", async () => {
    const { body } = await post("/api/ask", { question: "What will sales be next month?" });
    expect(body).toMatchObject({ understood: false, query: null, devices: null });
  });
});
