import { expect, test } from "vitest";
import { asFiled, find, judge, oneMoreRound, outcome, steps, usual } from "./plan.ts";
import { read } from "./parse.ts";
import { SAMPLE } from "./sample.ts";
import type { Job, Part, Plan, Studio } from "./types.ts";

const MON = "2027-01-11";
const part = (name: string, over: Partial<Part> = {}): Part => ({
  key: name, name, bar: 90, outputs: 0, minutes: 0, share: 10, ways: [],
  rounds: [{ round: 1, passed: 80, cases: 100 }, { round: 2, passed: 90, cases: 100 }], ...over,
});
const FLAT = [70, 70, 70].map((passed, i) => ({ round: i + 1, passed, cases: 100 }));
/** failures 40, 20: one more round reaches 10% */
const ONE = [60, 80].map((passed, i) => ({ round: i + 1, passed, cases: 100 }));
const job = (name: string, over: Partial<Job> = {}): Job => ({
  name, work: "", signed: true, says: "green", promised: "2027-01-18", fixed: false, fee: 100_000, lateCost: 1_000,
  roundDays: 5, prepDays: 0, approvalDays: 0, planned: 0, need: [0, 5, 0, 0, 0], parts: [part(`${name} / a`)], ...over,
});
const studio = (jobs: Job[], days = [5, 5, 5, 5, 5]): Studio =>
  ({ monday: MON, jobs, crew: { days, rate: [600, 800, 900, 700, 400], lead: [0, 0, 0, 0, 0] } });
const asIs = (s: Studio): Plan =>
  ({ order: s.jobs.filter((j) => j.signed).map((j) => j.name), ways: {}, freelance: [0, 0, 0, 0, 0] });

test("a launch short of people and a launch that is stuck get different verdicts", () => {
  const s = studio([
    job("First", { parts: [part("First / a", { rounds: ONE })] }),
    job("Behind", { parts: [part("Behind / a", { rounds: ONE })] }),
    job("Flat", { parts: [part("Flat / a", { rounds: FLAT })] }),
  ]);
  const o = outcome(s, asIs(s));
  expect(judge(s, asIs(s), o, "First")).toMatchObject({ kind: "holds" });
  expect(judge(s, asIs(s), o, "Behind")).toMatchObject({ kind: "people", craft: 1 });
  expect(judge(s, asIs(s), o, "Flat")).toMatchObject({ kind: "stuck" });
});

test("a launch that is late even with the whole studio on it needs time, not people", () => {
  const s = studio([job("Slow", { promised: "2027-01-12", parts: [part("Slow / a", { rounds: ONE })] })]);
  expect(judge(s, asIs(s), outcome(s, asIs(s)), "Slow")).toMatchObject({ kind: "time" });
});

test("the plan costs what its lines add up to", () => {
  const s = studio([job("A", {
    promised: "2027-01-11", lateCost: 1_000,
    parts: [part("A / a", { rounds: ONE }), part("A / b", { rounds: FLAT, ways: ["check"], outputs: 210, minutes: 4 })],
  })]);
  const o = outcome(s, { order: ["A"], ways: { "A / b": "check" }, freelance: [0, 1, 0, 0, 0] });
  // 210 x 4 minutes = 14 hours = 2 days a week, 8 weeks, at 400
  expect(o.cost.checks).toBe(6_400);
  // 4 weeks of 5 days at 800
  expect(o.cost.freelance).toBe(16_000);
  // Monday 18 January is one week after the promise
  expect(o.cost.late).toBe(1_000);
  expect(o.cost.total).toBe(23_400);
});

test("holding a part counts its share of the fee", () => {
  const s = studio([job("A", { parts: [part("A / a"), part("A / b", { rounds: FLAT, ways: ["hold"], share: 12 })] })]);
  expect(outcome(s, { ...asIs(s), ways: { "A / b": "hold" } }).cost.held).toBe(12_000);
});

test("the cheapest plan only changes who goes first when that is enough", () => {
  const s = studio([
    job("Loose", { promised: "2027-03-01", parts: [part("Loose / a", { rounds: ONE })] }),
    job("Tight", { fixed: true, parts: [part("Tight / a", { rounds: ONE })] }),
  ]);
  const found = find(s);
  expect(found.plan).toEqual({ order: ["Tight", "Loose"], ways: {}, freelance: [0, 0, 0, 0, 0] });
  expect(found.outcome.broken).toBe(0);
  expect(found.outcome.cost.total).toBe(0);
});

test("a stuck part is held or checked, whichever is cheaper, and never waited for", () => {
  const flat = (outputs: number) => studio([job("A", {
    parts: [part("A / a"), part("A / b", { rounds: FLAT, ways: ["hold", "check"], share: 10, outputs, minutes: 2 })],
  })]);
  // 210 outputs: 1 day a week x 8 x 400 = 3,200 against 10,000 of fee
  expect(find(flat(210)).plan.ways).toEqual({ "A / b": "check" });
  // 1,050 outputs: 5 days a week = 16,000
  expect(find(flat(1_050)).plan.ways).toEqual({ "A / b": "hold" });
});

test("ruling out a move makes the plan find the next cheapest", () => {
  const s = studio([job("A", {
    parts: [part("A / a"), part("A / b", { rounds: FLAT, ways: ["hold", "check"], share: 10, outputs: 210, minutes: 2 })],
  })]);
  expect(find(s, {}, ["check:A / b"]).plan.ways).toEqual({ "A / b": "hold" });
  const none = find(s, {}, ["check:A / b", "hold:A / b"]);
  expect(none.outcome.broken).toBe(1);
});

test("a client who will not move the date makes a late launch a broken one", () => {
  const s = studio([
    job("A", { parts: [part("A / a", { rounds: ONE })], fixed: true }),
    job("B", { parts: [part("B / a", { rounds: ONE })], lateCost: 500 }),
  ]);
  // waiting one week at 500 beats a freelancer at 16,000
  expect(find(s).plan.freelance).toEqual([0, 0, 0, 0, 0]);
  expect(find(s).outcome.cost.total).toBe(500);
  const firm = find(s, {}, ["late:B"]);
  expect(firm.plan.freelance).toEqual([0, 1, 0, 0, 0]);
  expect(firm.outcome).toMatchObject({ broken: 0, cost: { total: 16_000 } });
});

test("a job may not hold every part it has", () => {
  const s = studio([job("A", { parts: [part("A / a", { rounds: FLAT, ways: ["hold"], share: 100 })] })]);
  expect(find(s).outcome.broken).toBe(1);
});

test("the search finds the same cost as trying every plan", () => {
  const s = studio([
    job("A", { promised: "2027-01-18", lateCost: 9_000, parts: [part("A / a", { rounds: ONE }), part("A / b", { rounds: FLAT, ways: ["hold", "check"], share: 8, outputs: 300, minutes: 3 })] }),
    job("B", { promised: "2027-01-25", lateCost: 7_000, need: [2, 4, 3, 0, 1], parts: [part("B / a", { rounds: ONE, ways: ["hold"], share: 30 }), part("B / b")] }),
    job("C", { promised: "2027-01-18", fixed: true, need: [2, 3, 4, 0, 1], parts: [part("C / a", { rounds: ONE })] }),
  ]);
  let best = Infinity;
  const orders = [["A", "B", "C"], ["A", "C", "B"], ["B", "A", "C"], ["B", "C", "A"], ["C", "A", "B"], ["C", "B", "A"]];
  for (const order of orders) for (const ab of [undefined, "hold", "check"] as const) for (const ba of [undefined, "hold"] as const)
    for (let i = 0; i < 243; i++) {
      const freelance = [0, 1, 2, 3, 4].map((c) => Math.floor(i / 3 ** c) % 3);
      if (freelance.reduce((a, b) => a + b) > 2) continue;
      const ways = { ...(ab && { "A / b": ab }), ...(ba && { "B / a": ba }) };
      const o = outcome(s, { order, ways, freelance });
      if (!o.broken) best = Math.min(best, o.cost.total);
    }
  expect(best).toBeLessThan(Infinity);
  expect(find(s).outcome.cost.total).toBe(best);
});

// Left stuck, Tight keeps its people for good, so Loose never gets them either.
test("each step says which launch breaks without it", () => {
  const s = studio([
    job("Loose", { promised: "2027-03-01", parts: [part("Loose / a", { rounds: ONE })] }),
    job("Tight", { fixed: true, parts: [part("Tight / a", { rounds: ONE }), part("Tight / b", { rounds: FLAT, ways: ["hold"] })] }),
  ]);
  const list = steps(s, find(s));
  expect(list.map((x) => [x.kind, x.without])).toEqual([["order", ["Tight"]], ["hold", ["Tight", "Loose"]]]);
  expect(list.map((x) => x.noDate)).toEqual([[], ["Tight", "Loose"]]);
});

test("a pitch never takes people from signed work", () => {
  const signed = job("A", { parts: [part("A / a", { rounds: ONE })] });
  const pitch = job("New", { signed: false, planned: 1, parts: [] });
  const s = studio([signed, pitch]);
  const o = outcome(s, asIs(s));
  expect(o.runs.A.launch).toBe("2027-01-18");
  expect(o.runs.New.launch).toBe("2027-01-25");
});

const sample = () => read(SAMPLE).studio!;
const dates = (o: ReturnType<typeof outcome>) => Object.fromEntries(Object.entries(o.runs).map(([n, r]) => [n, r.launch]));

test("the sample as it stands: three of six fail, two of them for want of quality and one for want of people", () => {
  const s = sample();
  const o = outcome(s, asFiled(s));
  const kinds = Object.fromEntries(asFiled(s).order.map((n) => [n, judge(s, asFiled(s), o, n).kind]));
  expect(kinds).toEqual({
    "Brackwater Bank": "holds", "Larkmoor Grocers": "stuck", "Wrenholt Hotels": "holds", "Tessaly Skincare": "stuck",
    "Osterfield Sport": "holds", "Corvane Motors": "people",
  });
  expect(judge(s, asFiled(s), o, "Corvane Motors")).toMatchObject({ craft: 1, late: 6 });
  expect(o.runs["Corvane Motors"].launch).toBe("2027-03-23");
});

test("the sample plan, and what a client's no does to it", () => {
  const s = sample();
  const found = find(s);
  expect(found.complete).toBe(true);
  expect(found.plan.ways).toEqual({ "Larkmoor Grocers / Complaints": "hold", "Tessaly Skincare / Skin claims": "check" });
  expect(found.outcome.broken).toBe(0);
  // 10% of 480,000, 1.5 reviewer days x 8 weeks x 500, one late week of Osterfield Sport
  expect(found.outcome.cost).toMatchObject({ held: 48_000, checks: 6_000, late: 9_000, freelance: 0, total: 63_000 });
  expect(dates(found.outcome)["Osterfield Sport"]).toBe("2027-03-15");
  const firm = find(s, {}, ["late:Osterfield Sport"]);
  expect(firm.outcome).toMatchObject({ broken: 0, cost: { total: 66_000 } });
  expect(firm.outcome.runs["Brackwater Bank"].late).toBe(2);
  const both = find(s, {}, ["late:Osterfield Sport", "late:Brackwater Bank"]);
  expect(both.plan.freelance).toEqual([0, 1, 0, 0, 0]);
  expect(both.outcome).toMatchObject({ broken: 0, cost: { late: 0, freelance: 22_000, total: 76_000 } });
});

test("the sample against the usual answers", () => {
  const s = sample();
  const u = usual(s);
  expect(u.two.plan.freelance).toEqual([0, 1, 1, 0, 0]);
  expect(u.two.outcome.broken).toBe(3);
  expect(u.byDate.outcome.broken).toBe(2);
});

test("one more round in the sample plan costs Corvane Motors its fixed date and nothing else a fixed date", () => {
  const s = sample();
  const { plan, outcome: o } = find(s);
  const list = oneMoreRound(s, plan, o);
  expect(list.filter((x) => x.fixedMissed.length).map((x) => x.name)).toEqual(["Corvane Motors"]);
  expect(list.map((x) => x.name)).not.toContain("Larkmoor Grocers");
});

test("the pitch can be promised for 17 March with the plan, and for 21 April without it", () => {
  const s = sample();
  expect(outcome(s, asFiled(s)).runs["Mirevale Drinks"].launch).toBe("2027-04-21");
  expect(find(s).outcome.runs["Mirevale Drinks"].launch).toBe("2027-03-17");
});

test("twelve launches are searched in bounded time, and the plan says when it did not try everything", () => {
  const s = sample();
  const twice = { ...s, jobs: s.jobs.filter((j) => j.signed).flatMap((j) => [j, { ...j, name: `${j.name} 2`, parts: j.parts.map((p) => ({ ...p, key: `${p.key} 2` })) }]) };
  const at = performance.now();
  expect(find(twice).complete).toBe(false);
  expect(performance.now() - at).toBeLessThan(20_000);
});

test("a launch whose parts are all held is told apart from one short of people", () => {
  const s = studio([job("A", { parts: [part("A / a", { rounds: FLAT, ways: ["hold"] })] })]);
  const plan = { ...asIs(s), ways: { "A / a": "hold" } as const };
  expect(judge(s, plan, outcome(s, plan), "A")).toEqual({ kind: "empty" });
});
