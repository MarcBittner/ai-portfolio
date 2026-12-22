import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { buildApp } from "../src/app.js";
import { builtInReview } from "../src/review.js";
import { BASE_RULES, processBatch } from "../src/rules.js";
import { Store, type State } from "../src/store.js";

describe("rules", () => {
  it("rejects an unknown unit and converts a known one", () => {
    const reading = { id: 1, kit: "K", member: "M", marker: "hscrp" as const, value: 0.4 };
    expect(processBatch([{ ...reading, unit: "mg/dL" }], BASE_RULES)[0]).toMatchObject({ value: 4, flag: "high" });
    expect(processBatch([{ ...reading, unit: "g/L" }], BASE_RULES)[0]!.status).toBe("rejected");
  });

  it("has something to say when nothing is wrong", () => {
    const report = { received: 1, reported: 1, rejected: 0, duplicates: 0, outOfRange: 0, billed: 4 };
    expect(builtInReview({}, [], { before: report, after: report, flagChanges: [] }).findings).toHaveLength(1);
  });
});

const url = process.env.DATABASE_URL;

describe.skipIf(!url)("release flow", () => {
  const store = new Store(url!);
  const app = buildApp(store);
  const post = (path: string, payload: object = {}) => app.inject({ method: "POST", url: path, payload });
  const state = async () => (await app.inject("/api/state")).json() as State;
  const change = async (id: number) => (await state()).changes.find((c) => c.id === id)!;

  beforeAll(() => store.init());
  beforeEach(() => store.reset());
  afterAll(() => store.close());

  it("blocks the wrong conversion, then ships the fix and stops rejecting readings", async () => {
    expect((await state()).production.rejected).toBeGreaterThan(0);
    expect((await change(1)).stage).toBe("Fix needed");
    expect((await post("/api/changes/1/deploy")).statusCode).toBe(409);

    await post("/api/changes/1/revise", { factor: 0.09148, offset: 2.152 });
    expect((await post("/api/changes/1/approve", { reviewer: "Marcus" })).json().error).toContain("automated review");
    await post("/api/changes/1/review");
    expect((await post("/api/changes/1/approve", { reviewer: "Priya" })).statusCode).toBe(409);
    await post("/api/changes/1/approve", { reviewer: "Marcus" });
    expect((await post("/api/changes/1/deploy")).statusCode).toBe(200);
    expect((await state()).production.rejected).toBe(0);

    await post("/api/rollback");
    expect((await state()).production.rejected).toBeGreaterThan(0);
  });

  it("needs a clinical sign-off when flags move", async () => {
    await post("/api/changes/2/review");
    await post("/api/changes/2/approve", { reviewer: "Dana" });
    expect((await change(2)).replay!.flagChanges.length).toBeGreaterThan(0);
    expect((await post("/api/changes/2/deploy")).json().error).toContain("Clinical sign-off");
    await post("/api/changes/2/signoff");
    expect((await post("/api/changes/2/deploy")).statusCode).toBe(200);
  });

  it("drops re-uploaded kits from billing", async () => {
    const before = (await state()).production;
    await post("/api/changes/3/review");
    await post("/api/changes/3/approve", { reviewer: "Priya" });
    await post("/api/changes/3/deploy");
    const after = (await state()).production;
    expect(after.duplicates).toBe(5);
    expect(after.billed).toBe(before.billed - 20);
  });

  it("queues and processes an ingested reading", async () => {
    const res = await post("/api/readings", { kit: "KIT-9", member: "Member 99", marker: "apob", value: 1.2, unit: "g/L" });
    expect(res.json()).toMatchObject({ status: "reported", value: 120, flag: "high" });
    expect((await post("/api/readings", { kit: "KIT-9" })).statusCode).toBe(400);
  });
});
