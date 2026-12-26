import { describe, expect, it } from "vitest";
import { type Plan, bestOrder, hoursAnswer, leastHours, reasonFor, remedies, run } from "./engine";
import { readList } from "./list";
import { STEPS, sample } from "./sample";
import { note, remedyTitle, why } from "./words";

const ids = (p: Plan) => p.firms.map((f) => f.id);
const many = (n: number): Plan => {
  const p = sample(), like = p.firms[3];
  return { ...p, firms: Array.from({ length: n }, (_, i) => ({ ...like, id: `f${i + 1}`, name: `Firm ${i + 1}`, staff: 60 + i * 9, files: 3000 + i * 777 })) };
};

describe("the note names what the plan counts on", () => {
  const p = sample(), order = bestOrder(p, ids(p)).order;
  it("says that a closing condition is a condition, not something in place", () => {
    const r = remedies(p, order).find((w) => w.kind === "closing")!;
    const text = note(r.plan, r.outcome, 165);
    expect(text).toContain("Quarrystone Tax Group: floor in place at closing, 15 Feb");
    expect(text).toContain("- Quarrystone Tax Group closes only with the security floor in place. The seller does the work before 15 Feb.");
  });
  it("names the outside hours with their price, and a later freeze with both dates", () => {
    const failed = { ...p, firms: p.firms.map((f) => (f.id === "f4" ? { ...f, failsFirst: ["mfa"] } : f)) };
    const again = bestOrder(failed, order).order;
    const hours = remedies(failed, again).find((w) => w.kind === "hours")!;
    expect(note(hours.plan, hours.outcome, 165)).toContain("- Outside help: 16 Identity hours a week for 4 weeks, $10,560 at $165 an hour.");
    const slow = many(3), later = remedies(slow, ids(slow)).find((w) => w.kind === "later")!;
    expect(note(later.plan, later.outcome, 165)).toMatch(/- Firm \d starts its busy season freeze on 8 Feb, not on 1 Feb\./);
  });
  it("says that new extra help replaces the extra help in the plan", () => {
    const failed = { ...p, extra: [8, 0, 0], extraWeeks: 1, firms: p.firms.map((f) => (f.id === "f4" ? { ...f, failsFirst: ["mfa"] } : f)) };
    const hours = remedies(failed, bestOrder(failed, order).order).find((w) => w.kind === "hours")!;
    expect(remedyTitle(failed, hours)).toBe("Change the extra help to 16 Identity hours a week for 4 weeks");
  });
});

describe("the reasons are true", () => {
  it("does not blame other firms when the hours are too few for this firm alone", () => {
    const p = { ...sample(), hours: [5, 40, 30] };
    p.firms = [p.firms[3]];
    expect(why(p, "f4", reasonFor(p, ["f4"], "f4"))).toBe("Too few Identity hours before 1 Feb, even with this firm at the top.");
  });
  it("does not call a finished connection late", () => {
    const p = sample();
    p.firms[0] = { ...p.firms[0], done: STEPS.map((s) => s.id), connectBy: "2026-12-15" };
    expect(run(p, ids(p)).latePromises).not.toContain("f1");
  });
  it("gives no spare weeks to a season beyond the 80 weeks it plans", () => {
    const p = { ...sample(), hours: [0, 0, 0] };
    p.firms[0] = { ...p.firms[0], freezeFrom: "2028-12-01", freezeTo: "2029-02-01" };
    expect(run(p, ids(p)).firms[0].slack).toBe(null);
  });
  it("keeps hours readable when the team's hours have a fraction", () => {
    const p = { ...sample(), hours: [33.3, 40.1, 30.7] };
    for (const week of run(p, ids(p)).usedByWeek) for (const h of week ?? []) expect(String(h).length).toBeLessThan(6);
  });
});

describe("extra hours", () => {
  it("says whether they were not tried, not enough or not needed", () => {
    expect(hoursAnswer(many(8), ids(many(8)))).toBe("untried");
    expect(hoursAnswer(many(7), ids(many(7)))).toBe("short");
    const p = sample();
    expect(hoursAnswer(p, bestOrder(p, ids(p)).order)).toBe("useless");
  });
  it("finds an order that really works with the hours it names", () => {
    const p = many(3), h = leastHours(p, ids(p), 0)!;
    expect(run({ ...p, extra: h.extra, extraWeeks: h.weeks }, h.order).belowFirms).toEqual([]);
  });
});

describe("dates from a spreadsheet", () => {
  const read = (closes: string) => readList(`name,staff,client files,closes\nOak,12,5,${closes}`, STEPS);
  it("reads month/day/year", () => {
    expect(read("2/15/2027").firms[0].closes).toBe("2027-02-15");
    expect(read("02/05/2027").problems).toEqual([]);
  });
  it("refuses a day that does not exist", () => expect(read("15/2/2027").problems[0]).toMatch(/closes must be a date such as 2027-02-15 or 2\/15\/2027/));
  it("cuts a very long fault short", () => expect(readList(`name,staff,client files,closes,done\nOak,1,1,2027-01-01,${"x".repeat(9000)}`, STEPS).problems[0].length).toBeLessThan(200));
});
