import { describe, expect, it } from "vitest";
import { burden, decide, judgePilot, needToFund, priceOfPromise, prepare, solve, solveBySearch, waysOut } from "./engine";
import { ceoNote } from "./explain";
import type { Data, Pilot, Work } from "./types";

const work = (name: string, w: Partial<Work> & { t?: number }): Work => ({
  name, sponsor: "", claim: 0, evidence: "finance", cashOnce: 0, cashYear: 0, quarters: 1, mustBy: 0,
  optionOf: "", needs: "", fixes: "", removes: 0, ...w, weeks: w.weeks ?? { T: w.t ?? 0 },
});

// One team: 2 engineers x 10 weeks = 20, less 4 to keep things running, less 160 h of incidents (4 weeks) = 12.
// A week costs $1,000, an hour with funding stopped $100, value is judged over 4 quarters.
const base = (list: Work[]): Data => ({
  teams: [{ name: "T", engineers: 2, runWeeks: 4 }],
  work: list,
  incidents: [{ id: "I1", date: "2026-01-05", showedIn: "Screen", cause: "DB", team: "T", hours: 160, stopped: 40 }],
  pilots: [],
  settings: { horizon: 4, weeksPerEngineer: 10, weekCost: 1000, stopCost: 100, estimatePct: 50, logWeeks: 13, contract: 0 },
});
const fix = work("Fix", { t: 6, fixes: "DB", removes: 50 });
const a = work("A", { t: 10, claim: 40000 });
const b = work("B", { t: 14, claim: 64000 });

describe("the plan", () => {
  it("does the paying feature first when only two jobs compete", () => {
    // A now 30,000-10,000 = 20,000. Fix next: 2 quarters x (2 weeks + $2,000 of stoppage) = 8,000-6,000 = 2,000.
    const p = solve(prepare(base([fix, a])));
    expect(p.ok && p.slots).toEqual({ Fix: "next", A: "now" });
    expect(p.ok && p.value).toBeCloseTo(22000);
  });

  it("does the repair first when the weeks it returns let a bigger job fit", () => {
    // B needs 14 weeks. Only a repair done now lifts next quarter from 12 to 14.
    // Fix now: 3 x 4,000 - 6,000 = 6,000. B next: 32,000 - 14,000 = 18,000. Together 24,000 beats 22,000.
    const p = solve(prepare(base([fix, a, b])));
    expect(p.ok && p.slots).toEqual({ Fix: "now", A: "none", B: "next" });
    expect(p.ok && p.value).toBeCloseTo(24000);
    expect(p.ok && p.rooms[1].T).toBeCloseTo(14);
  });

  it("prices a promise by what it pushes out", () => {
    const r = priceOfPromise(base([fix, a, b]), {}, "A");
    expect(r.ok && r.cost).toBeCloseTo(2000);
    expect(r.ok && r.moves).toEqual([
      { name: "Fix", from: "now", to: "next" },
      { name: "A", from: "none", to: "now" },
      { name: "B", from: "next", to: "none" },
    ]);
  });

  it("refuses a promise that cannot be kept and says what is in the way", () => {
    const tooBig = priceOfPromise(base([fix, a, b]), {}, "B");
    expect(tooBig).toMatchObject({ ok: false, why: "room", short: [{ team: "T", quarter: 1, need: 14, have: 12 }] });
    const early = priceOfPromise(base([fix, work("C", { t: 1, claim: 90000, needs: "Fix" })]), {}, "C");
    expect(early).toMatchObject({ ok: false, why: "needs", needs: "Fix" });
  });

  it("waits for the job a piece of work depends on, and pays for that job when it is worth it", () => {
    const enabler = work("Pipe", { t: 5 });
    const p = solve(prepare(base([enabler, work("C", { t: 5, claim: 40000, needs: "Pipe" })])));
    expect(p.ok && p.slots).toEqual({ Pipe: "now", C: "next" });
    expect(p.ok && p.value).toBeCloseTo(20000 - 10000);
  });

  it("picks one of two designs, and the longer view can change which", () => {
    const patch = work("Patch", { t: 4, fixes: "DB", removes: 40, optionOf: "Database" });
    const split = work("Split", { t: 10, fixes: "DB", removes: 90, optionOf: "Database" });
    // Over 4 quarters: patch 3 x 3,200 - 4,000 = 5,600; split 3 x 7,200 - 10,000 = 11,600.
    // With $0 stoppage cost: patch 3 x 1,600 - 4,000 = 800; split 3 x 3,600 - 10,000 = 800 -> make split 11 weeks: -200.
    const d = base([patch, { ...split, weeks: { T: 11 } }]);
    d.settings.stopCost = 0;
    expect(slots(d)).toEqual({ Patch: "now", Split: "none" });
    d.settings.horizon = 8; // patch 7 x 1,600 - 4,000 = 7,200; split 7 x 3,600 - 11,000 = 14,200
    expect(slots(d)).toEqual({ Patch: "none", Split: "now" });
  });

  it("splits a two-quarter job across both quarters", () => {
    const p = solve(prepare(base([work("Long", { t: 20, quarters: 2, claim: 100000 })])));
    expect(p.ok && p.slots.Long).toBe("span");
    expect(p.ok && p.used.map((u) => u.T)).toEqual([10, 10]);
    expect(p.ok && p.value).toBeCloseTo(30000);
  });

  it("does not count the same repaired hours twice", () => {
    const f2 = { ...fix, name: "Fix2", weeks: { T: 1 } };
    // Both now: 75% removed, 3 x 6,000 - 7,000 = 11,000.
    const p = solve(prepare(base([fix, f2])));
    expect(p.ok && p.value).toBeCloseTo(11000);
  });

  it("matches a full search on random companies", () => {
    let seed = 7;
    const r = (n: number) => ((seed = (seed * 48271) % 2147483647) % n);
    let answered = 0;
    for (let k = 0; k < 150; k++) {
      const list = Array.from({ length: 7 }, (_, i) =>
        work(`W${i}`, {
          weeks: { T: r(9), U: r(9) }, claim: r(5) * 20000, cashYear: r(3) * 1000, quarters: r(4) ? 1 : 2,
          mustBy: r(9) ? 0 : (1 + r(2)) as 1 | 2, optionOf: r(4) ? "" : "G", needs: i && !r(3) ? `W${r(i)}` : "",
          fixes: r(2) ? ["DB", "Net"][r(2)] : "", removes: 20 + r(70),
        }));
      const d = base(list);
      d.teams.push({ name: "U", engineers: 2, runWeeks: 3 });
      d.incidents.push({ id: "I2", date: "", showedIn: "X", cause: "Net", team: "U", hours: 120, stopped: 9 });
      const fast = solve(prepare(d)), slow = solveBySearch(prepare(d));
      expect(fast.ok).toBe(slow.ok);
      if (fast.ok && slow.ok) { answered++; expect(fast.exact).toBe(true); expect(fast.value).toBeCloseTo(slow.value, 4); }
    }
    expect(answered).toBeGreaterThan(80);
  });
});
it("gives up in time on a list it cannot search, and says so", () => {
  const list = Array.from({ length: 14 }, (_, i) => work(`W${i}`, { claim: 150000 + i * 3500, fixes: "DB", removes: 40, weeks: { T: 7 + (i % 5), U: 5 + (i % 7) } }));
  const d = base(list);
  d.teams = [{ name: "T", engineers: 9, runWeeks: 20 }, { name: "U", engineers: 8, runWeeks: 20 }];
  d.settings = { ...d.settings, weeksPerEngineer: 11, weekCost: 4200, stopCost: 2400 };
  const c = decide(d, {});
  expect(c.plan.ok && c.plan.exact).toBe(false);
  expect(c.shown.value).toBeGreaterThan(0);
  expect(needToFund(d, {}, "W0")).toBeNaN();
  expect(ceoNote(d, c)).toContain("A better plan may exist");
});

const slots = (d: Data) => { const p = solve(prepare(d)); return p.ok ? p.slots : null; };

describe("the calls", () => {
  it("tells no room from not worth it, and names the other design", () => {
    const c = decide(base([fix, a, b, work("Vanity", { t: 3, claim: 1000 })]), {});
    const call = (n: string) => c.calls.find((x) => x.name === n)!.call;
    expect([call("Fix"), call("A"), call("B"), call("Vanity")]).toEqual(["fund", "hold", "next", "stop"]);
    const o = decide(base([{ ...fix, optionOf: "G" }, { ...fix, name: "Dear", weeks: { T: 9 }, optionOf: "G" }]), {});
    expect(o.calls.map((x) => x.call)).toEqual(["fund", "other"]);
  });

  it("counts half of an unmeasured claim and all of a measured one", () => {
    const m = prepare(base([{ ...a, evidence: "estimate" }, { ...a, name: "A2" }]));
    expect(m.counted).toEqual({ A: 20000, A2: 40000 });
  });

  it("finds the value at which a refused job would be funded", () => {
    // Vanity needs 3 weeks: worth it now when 0.75 v > 3,000, so above $4,000 a year.
    expect(needToFund(base([work("Vanity", { t: 3, claim: 1000 })]), {}, "Vanity")! / 1000).toBeCloseTo(4, 1);
    expect(needToFund(base([work("Huge", { t: 50, claim: 1000 })]), {}, "Huge")).toBeNull();
  });
});

describe("pilot results", () => {
  const arm = { files: 100, minutes: 40, sd: 10, errors: 5 };
  const pilot: Pilot = { work: "AI", without: arm, withTool: { ...arm, minutes: 30 }, casesYear: 1000, dollarsHour: 60, costError: 0, costCase: 0 };

  it("counts the low end of the measured saving", () => {
    // $10 a file, standard error sqrt(1 + 1) = 1.4142, low end 10 - 1.645 x 1.4142 = 7.674.
    const j = judgePilot(pilot);
    expect(j.perCase).toBeCloseTo(10);
    expect(j.low).toBeCloseTo(7.674, 2);
    expect(j.counted).toBeCloseTo(7674, 0);
  });

  it("charges the tool for the mistakes it adds", () => {
    // 5 more errors in 100 at $200 eat the $10 saving.
    const j = judgePilot({ ...pilot, costError: 200, withTool: { ...pilot.withTool, errors: 10 } });
    expect(j.perCase).toBeCloseTo(0);
    expect(j.counted).toBe(0);
  });

  it("counts nothing from fewer than 30 cases a side", () => {
    expect(judgePilot({ ...pilot, without: { ...arm, files: 29 } })).toMatchObject({ tooFew: true, counted: 0 });
  });
});

describe("when the promises do not fit", () => {
  const two = (engineers: number): Data => {
    const d = base([work("Audit", { t: 12, mustBy: 1 })]);
    d.teams = [{ name: "T", engineers, runWeeks: 4 }, { name: "U", engineers: 3, runWeeks: 4 }];
    return d;
  };
  it("says who is short by how much, and only offers ways out that work", () => {
    expect(solve(prepare(two(2))).ok).toBe(true);
    // One engineer: 10 - 4 - 4 = 2 weeks, 12 needed.
    const c = decide(two(1), {});
    expect(c.plan.ok).toBe(false);
    expect(c.short).toEqual([{ team: "T", quarter: 1, need: 12, have: 2 }]);
    const ways = waysOut(two(1), {});
    expect(ways.map((w) => w.label)).toContain("Move 1 engineer from U to T");
    expect(ways.map((w) => w.label)).not.toContain('Move the date of "Audit" to next quarter');
    for (const w of ways) expect(solve(prepare(w.data, w.locks)).ok).toBe(true);
  });
  it("offers to release a promise", () => {
    const d = base([a, work("Audit", { t: 12, mustBy: 1 })]);
    const w = waysOut(d, { A: "promise" });
    expect(w.map((x) => x.label)).toContain('Release the promise on "A"');
  });
});

it("traces lost hours to the cause, not the screen that showed it", () => {
  const d = base([]);
  const i = d.incidents[0];
  d.incidents = [
    { ...i, id: "1", hours: 10, stopped: 2 }, { ...i, id: "1", team: "U", hours: 5, stopped: 2 },
    { ...i, id: "2", hours: 30, stopped: 0 }, { ...i, id: "3", cause: "Own code", hours: 5, stopped: 1 },
  ];
  const s = burden(d);
  expect(s.incidents).toBe(3);
  expect(s.causes[0]).toEqual({ name: "DB", hours: 45, stopped: 2, incidents: 2 });
  expect(s.loudest).toEqual({ name: "Screen", incidents: 3, topCause: "DB", topShare: 0.9 });
});
