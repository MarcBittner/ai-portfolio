import { describe, expect, it } from "vitest";
import { buildPlan, comparePlans } from "../src/core/plan";
import type { Evaluated, Hours } from "../src/core/types";

const caps = { dev: 40, content: 40, claims: 10, seo: 40 };
const h = (x: Partial<Hours>): Hours => ({ dev: 0, content: 0, claims: 0, seo: 0, ...x });
const item = (id: string, value: number, hours: Partial<Hours>, more: Partial<Evaluated> = {}): Evaluated => ({
  id, type: "refresh", pages: ["/" + id], title: id, wording: "", requester: "", source: "found", hours: h(hours),
  clicks: { base: 100, expected: 40, low: 20, high: 60 }, answers: { base: 0, expected: 0, low: 0, high: 0 },
  value, basis: "", claims: { level: "green", reasons: [], hours: 0 }, readable: 10, before: 100, ...more,
});
const status = (p: ReturnType<typeof buildPlan>) => Object.fromEntries(p.lines.map((l) => [l.id, l.status]));

describe("one ranked list", () => {
  it("ranks by value for the share of the month used, not by value", () => {
    // a: 100 / (20/40) = 200; b: 60 / (4/40) = 600
    const p = buildPlan([item("a", 100, { dev: 20 }), item("b", 60, { dev: 4 })], caps, 0);
    expect(p.lines.map((l) => [l.id, l.rank, Math.round(l.score)])).toEqual([["b", 1, 600], ["a", 2, 200]]);
  });
  it("when a team is full the item waits, and a smaller one below may still go", () => {
    const p = buildPlan([item("a", 900, { dev: 30 }), item("b", 500, { dev: 20 }), item("c", 50, { dev: 5 })], caps, 0);
    expect(status(p)).toEqual({ a: "go", b: "wait", c: "go" });
    expect(p.lines.find((l) => l.id === "b")!.reason).toMatch(/20 .*development hours.*10/i);
    expect(p.used.dev).toBe(35);
  });
  it("a team with no hours makes the item wait instead of dividing by zero", () => {
    const p = buildPlan([item("a", 900, { dev: 1 })], { ...caps, dev: 0 }, 0);
    expect(p.lines[0]).toMatchObject({ status: "wait", score: 0 });
  });
  it("holds a forbidden claim whatever it is worth, and gives it no hours", () => {
    const p = buildPlan([item("a", 9999, { dev: 40 }, { claims: { level: "red", reasons: ["cures"], hours: 0 } }), item("b", 1, { dev: 40 })], caps, 0);
    expect(status(p)).toEqual({ a: "held", b: "go" });
  });
  it("lets only one change onto a page, since two cannot be told apart later", () => {
    const p = buildPlan([item("a", 100, { dev: 1 }, { pages: ["/x"] }), item("b", 50, { dev: 1 }, { pages: ["/x"] })], caps, 0);
    expect(status(p)).toEqual({ a: "go", b: "wait" });
    expect(p.lines[1].reason).toMatch(/one change/i);
  });
  it("frees the page again when the better item does not fit", () => {
    const p = buildPlan([item("a", 9000, { dev: 41 }, { pages: ["/x"] }), item("b", 50, { dev: 1 }, { pages: ["/x"] })], caps, 0);
    expect(status(p)).toEqual({ a: "wait", b: "go" });
  });
  it("sets aside work that wins nothing back", () => {
    const p = buildPlan([item("a", 0, { dev: 1 }, { source: "request" })], caps, 0);
    expect(p.lines[0]).toMatchObject({ status: "none", rank: null });
  });
  it("batches small items of one kind into a single line", () => {
    const p = buildPlan([item("a", 10, { seo: 2 }), item("b", 15, { seo: 2 }), item("c", 500, { seo: 2 }), item("d", 12, { seo: 1 }, { type: "snippet" })], caps, 20);
    const batch = p.lines.find((l) => l.members)!;
    expect(batch.members!.map((m) => m.id).sort()).toEqual(["a", "b"]);
    expect(batch.value).toBe(25);
    expect(batch.hours.seo).toBe(4);
    expect(p.lines).toHaveLength(3);
  });
  it("takes a page out of a batch when that page already gets a bigger change", () => {
    const p = buildPlan([item("big", 900, { dev: 1 }, { pages: ["/a"] }), item("a", 10, { seo: 2 }), item("b", 15, { seo: 2 }), item("c", 12, { seo: 2 })], caps, 20);
    expect(p.lines.find((l) => l.members)!.members!.map((m) => m.id).sort()).toEqual(["b", "c"]);
    expect(p.lines.find((l) => l.id === "a")!.status).toBe("wait");
  });
  it("does not pool long jobs", () => {
    const p = buildPlan([item("a", 10, { content: 8 }), item("b", 15, { content: 8 })], caps, 20);
    expect(p.lines.every((l) => !l.members)).toBe(true);
  });
  it("says what moved between two plans and why", () => {
    const items = [item("a", 900, { dev: 30 }), item("b", 500, { dev: 10 })];
    const moves = comparePlans(buildPlan(items, caps, 0), buildPlan(items, { ...caps, dev: 30 }, 0));
    expect(moves).toHaveLength(1);
    // b scores 500 / (10/40) = 2,000 and a 900 / (30/40) = 1,200, so b takes its hours first and 20 are left for a
    expect(moves[0]).toMatchObject({ id: "a", from: "go", to: "wait" });
    expect(moves[0].reason).toMatch(/development/i);
  });
});
