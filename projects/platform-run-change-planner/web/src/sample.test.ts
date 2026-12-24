import { expect, it } from "vitest";
import { START } from "./defaults";
import { evaluate, forecast, instead, type Settings } from "./engine";
import { SAMPLE } from "./sample";
import { readAll } from "./tables";
import { advice, dates, differences, freezeWeeks, holding, kept, money, movedHours, movedTypes, note, open, trade } from "./words";

const data = readAll(SAMPLE).data!;
const run = (more: Partial<Settings> = {}) => evaluate(data, { ...START, ...more });
const e = run();
const codes = (a: { code: string }[]) => a.map((i) => i.code);

it("counts each hour of the log once: 11 people, 13 weeks, 32 hours", () => {
  const m = movedHours(e.sorted);
  expect(m.total).toBe(11 * 13 * 32);
  expect(m.runCharged + m.toRun - m.toChange).toBe(m.runTrue);
  // The weekly run hours in scripts/make-sample.mjs, added up for each skill. Fixes to P-18 stay with it: they end in week 11, live week 7 plus 4.
  expect(m.runTrue).toBe(429 + 644 + 624 + 292);
});

it("shows all dates holding on paper and most of them breaking once the hours are sorted", () => {
  expect(holding(data.items, forecast(data, START, e.charged))).toHaveLength(open(data.items).length);
  expect(codes(holding(data.items, forecast(data, START, e.actual)))).toEqual(["P-22", "P-24", "P-26"]);
  expect(codes(holding(data.items, e.options[0].replay))).toEqual(["P-22", "P-24", "P-26"]);
});

it("finds no way out inside the first limit and names the cheapest and the best", () => {
  const a = advice(e, START);
  // 16 and 24 hours a week, 11 weeks, $150.
  expect(a).toMatchObject({ ok: false, raise: [16 * 11 * 150, 24 * 11 * 150] });
  expect(e.options.find((o) => o.kind === "extend")!.faults[0]).toBe("P-21 must land by week 7 and lands in week 9.");
});

it("takes the way out once the limit is raised, and its dates hold in the replay", () => {
  const set = { ...START, cap: 39600 };
  const r = evaluate(data, set);
  expect(r.recommended!.id).toBe("add:Integration:24");
  expect(advice(r, set).title).toBe("Advice: Bring in one more Integration contractor, 24 hours a week from week 3.");
  expect(kept(r.recommended!)).toEqual({ dates: 7, hold: 7, broken: [] });
});

it("breaks a date in the replay when only an average week is set aside", () => {
  expect(kept(run({ cover: "avg", cap: 39600 }).recommended!)).toEqual({ dates: 7, hold: 6, broken: ["P-23"] });
});

it("warns in the advice when a new date does not survive the replay", () => {
  const set = { ...START, cap: 39600, cover: "avg" as const };
  expect(advice(evaluate(data, set), set).text).toContain("In the replay P-23 would miss the new date.");
});

it("explains what a changed input did", () => {
  const two = dates(run({ cap: 39600 }).recommended!.plan);
  expect(differences(two, dates(run({ cap: 39600, choice: { "P-28": "keep" } }).recommended!.plan)).join(" ")).toMatch(/P-28 now lands in week \d+\./);
  expect(differences(two, two)).toEqual([]);
});

it("says what a late item would cost if it went first", () => {
  const set = { ...START, cap: 39600 };
  const o = evaluate(data, set).recommended!;
  expect(trade("P-25", o, instead(data, set, o, "P-25"))).toMatch(/^Going first, it could land in week \d+, but .+: \$[\d,]+ less in 12 months\.$/);
  expect(trade("P-23", o, instead(data, set, o, "P-23"))).toBe("");
});

it("writes a note that names the money, the dates, what stops and the risk", () => {
  const set = { ...START, cap: 39600 };
  const r = evaluate(data, set);
  const text = note(data, set, r, r.recommended!);
  // Run is short 8 hours a week in weeks 7 to 13: 56 hours at $150.
  expect(text).toContain("$39,600 more this quarter: $8,400 for run work and $31,200 for enhancements.");
  expect(text).toContain("P-21 Visit verification file in the new state format: week 6 (announced: week 7), must land");
  expect(text).toMatch(/NOT THIS QUARTER\nP-28 Branch margin report: /);
  expect(text).toContain("Run cost $192,348 last quarter by its tickets, $77,348 over its budget of $115,000. Enhancements cost $249,028, $80,972 under their budget of $330,000.");
  expect(text).toContain("all 7 new dates hold");
  const bad = note(data, START, e, e.options[1]);
  expect(bad).toContain("P-21 must land by week 7 and does not land this quarter.");
});

it("reads freeze weeks and refuses others", () => {
  expect(freezeWeeks("12, 3 12")).toEqual([3, 12]);
  expect(freezeWeeks("")).toEqual([]);
  expect(freezeWeeks("14")).toBeNull();
  expect(freezeWeeks("soon")).toBeNull();
});

it("writes money below zero with the sign in front", () => expect(money(-1234.4)).toBe("-$1,234"));

it("does not explain a gap that is not there", () => {
  const clean = { ...data, log: data.log.map((l) => ({ ...l, charged: l.type === "build" && l.charged !== "RUN" ? l.charged : "RUN", type: l.type === "build" && l.charged !== "RUN" ? "build" : "incident" })) };
  const r = evaluate(clean, START);
  const text = note(clean, START, r, r.options[1]);
  expect(text).toContain("The books said the same.");
  expect(text).not.toContain("0 hours of run work");
});

it("names the ticket types that were charged to enhancements, whatever they are called", () => {
  expect(movedTypes(e.sorted)).toBe("incident, security fix, vendor update, defect and service request");
});
