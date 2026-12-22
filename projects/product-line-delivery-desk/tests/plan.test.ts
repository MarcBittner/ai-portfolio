import type { AddressInfo } from "node:net";
import { describe, expect, it } from "vitest";
import { aiAdoption, lineScorecards, median } from "../src/metrics.js";
import { executiveUpdate, portfolio, preview, validate, type Decision } from "../src/plan.js";
import { createApp } from "../src/server.js";

const empty = () => new Map<string, Decision>();
const screener = { milestone: "winter-screener", cut: ["ws-spanish", "ws-export"], borrow: 2, from: "instruction", partners: 2 };

describe("metrics", () => {
  it("takes the median", () => {
    expect(median([3, 1, 2])).toBe(2);
    expect(median([4, 1, 2, 3])).toBe(2.5);
    expect(median([])).toBe(0);
  });

  it("scores every product line over four quarters", () => {
    const cards = lineScorecards();
    expect(cards).toHaveLength(3);
    for (const c of cards) {
      expect(c.trend).toHaveLength(4);
      expect(c.now.cycleDays).toBeLessThan(c.yearAgo.cycleDays);
      expect(c.now.predictability).toBeGreaterThan(c.yearAgo.predictability);
    }
  });

  it("flags only the team whose AI-assisted changes fail more", () => {
    expect(aiAdoption().filter((t) => t.flag).map((t) => t.team)).toEqual(["Screeners"]);
  });
});

describe("trade-offs", () => {
  it("starts with a milestone that will miss its school date", () => {
    expect(portfolio(empty()).milestones.find((m) => m.id === "winter-screener")!.status).toBe("will miss");
  });

  it("recovers the date and shows the cost to the lending line", () => {
    const result = preview(empty(), screener);
    const after = result.after.milestones.find((m) => m.id === "winter-screener")!;
    expect(after.status).toBe("on track");
    expect(result.moved.map((m) => m.id)).toContain("fall-booking");
    expect(result.after.budget.total).toBeGreaterThan(result.before.budget.total);
  });

  it("refuses to defer the minimum release", () => {
    expect(() => validate({ milestone: "winter-screener", cut: ["ws-a11y"] })).toThrow(/minimum release/);
  });

  it("refuses to borrow from the same line", () => {
    expect(() => validate({ milestone: "winter-screener", borrow: 1, from: "assessment" })).toThrow(/another product line/);
  });

  it("writes risks, decisions, spend and the ask", () => {
    expect(executiveUpdate(empty())).toContain("after the winter testing window");
    const saved = empty().set("winter-screener", validate(screener));
    const text = executiveUpdate(saved);
    expect(text).toContain("defer Spanish item bank");
    expect(text).toMatch(/\$\d\.\d\dM of \$3\.15M/);
  });
});

describe("api", () => {
  it("saves and resets a decision", async () => {
    const server = createApp();
    await new Promise<void>((done) => server.listen(0, done));
    const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    const post = (path: string, body: unknown) => fetch(base + path, { method: "POST", body: JSON.stringify(body) });
    expect((await fetch(`${base}/health`)).status).toBe(200);
    expect((await post("/api/decisions", screener)).status).toBe(201);
    expect((await post("/api/decisions", { milestone: "nope" })).status).toBe(400);
    const state = (await (await fetch(`${base}/api/state`)).json()) as { decisions: unknown[] };
    expect(state.decisions).toHaveLength(1);
    const reset = (await (await post("/api/reset", {})).json()) as { decisions: unknown[] };
    expect(reset.decisions).toHaveLength(0);
    server.close();
  });
});
