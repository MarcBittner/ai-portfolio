import { describe, expect, it } from "vitest";
import type { Plan, Proof, Start } from "./types";
import { cell, headline, ledger, shortDay, spans } from "./view";

const start = { days: ["2026-09-18", "2026-09-19", "2026-10-04"], weeks: ["2026-09-14", "2026-09-28"], habit: ["2026-10-04"], full_steps: 145 } as unknown as Start;
const check = { held: false, findings: [], set_aside: [], repeated: 0, rows: 3, new: 3, changed: 0, known: 0 };
const plan: Plan = { check, steps: [{ model: "sessions", day: "2026-09-18", why: "w" }, { model: "article_week", day: "2026-09-14", why: "w" }] };
const proof: Proof = {
  plan: { steps: 2, wrong_rows: 0, wrong_days: [] }, habit: { steps: 13, wrong_rows: 9, wrong_days: [{ model: "sessions", day: "2026-09-18", rows: 9 }] },
  full: { steps: 145 }, revenue_gap: 0, changes: { weeks: [], articles: [] },
};

describe("grid", () => {
  it("shows planned, built and missed cells", () => {
    expect(cell("sessions", "2026-09-18", start, plan, { at: "planned" })).toMatchObject({ planned: true, built: false, missed: false });
    expect(cell("sessions", "2026-09-18", start, plan, { at: "crashed", done: 1, text: "" }).built).toBe(true);
    expect(cell("article_week", "2026-09-14", start, plan, { at: "crashed", done: 1, text: "" }).built).toBe(false);
    expect(cell("sessions", "2026-09-18", start, plan, { at: "proved", proof })).toMatchObject({ built: true, missed: true });
    expect(cell("sessions", "2026-10-04", start, plan, { at: "planned" }).habit).toBe(true);
    expect(cell("article_week", "2026-09-28", start, plan, { at: "planned" }).habit).toBe(true);
  });
  it("counts finished steps by table", () => {
    const models = { ...start, models: ["sessions", "ad_revenue", "article_week"] } as Start;
    expect(ledger(models, plan, { at: "crashed", done: 1, text: "" })).toEqual([{ model: "sessions", steps: 1, done: 1 }, { model: "article_week", steps: 1, done: 0 }]);
  });
  it("gives a week the columns of its days", () => {
    expect(spans("article_week", start)).toEqual([{ day: "2026-09-14", span: 2 }, { day: "2026-09-28", span: 1 }]);
  });
});

describe("headline", () => {
  it("names the size of the plan", () => {
    expect(headline(start, plan, { at: "planned" }, "note")).toContain("2 of 145");
  });
  it("says that nothing is to do for a known file", () => {
    expect(headline(start, { check: { ...check, new: 0, known: 3 }, steps: [] }, { at: "planned" }, "note")).toContain("Nothing to rebuild");
  });
  it("does not call unusable rows known", () => {
    expect(headline(start, { check: { ...check, new: 0, known: 0 }, steps: [] }, { at: "planned" }, "note")).toContain("No row of this file can be loaded");
  });
  it("says that a correction can change only the raw rows", () => {
    const quiet = { check: { ...check, new: 0, known: 0, changed: 1 }, steps: [] };
    expect(headline(start, quiet, { at: "planned" }, "note")).toContain("1 corrected row changes no table");
    expect(headline(start, quiet, { at: "published", steps: 0, proof }, "note")).toContain("Published");
  });
  it("does not call a bad result good", () => {
    const bad = { ...proof, plan: { ...proof.plan, wrong_rows: 4 } };
    expect(headline(start, plan, { at: "proved", proof: bad }, "note")).toContain("Do not publish");
  });
});

it("writes days the short way", () => expect(shortDay("2026-09-05")).toBe("5 Sep"));
