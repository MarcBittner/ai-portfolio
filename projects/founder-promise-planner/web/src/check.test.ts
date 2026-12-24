import { describe, expect, it } from "vitest";
import { checkPlan, LIMITS } from "./check";
import { addWorkdays } from "./dates";
import { options, solve } from "./engine";
import { SAMPLE } from "./sample";
import type { Plan } from "./types";

const edit = (change: (p: any) => void) => {
  const p = structuredClone(SAMPLE) as any;
  change(p);
  return checkPlan(p).errors.join(" ");
};

describe("a plan from outside", () => {
  it("accepts its own download", () => {
    expect(checkPlan(JSON.parse(JSON.stringify(SAMPLE))).plan).toEqual(SAMPLE);
  });

  it("names what is wrong", () => {
    expect(checkPlan([]).errors[0]).toContain("not a plan");
    expect(checkPlan({}).plan).toBeNull();
    expect(edit((p) => { p.promises[0].date = "2027-02-30"; })).toContain("Harbor Lane Foods, date: needs a real date");
    expect(edit((p) => { p.promises[0].needs = [{ piece: "ghost" }]; })).toContain('needs "ghost"');
    expect(edit((p) => { p.promises[0].needs = []; })).toContain("at least one piece");
    expect(edit((p) => { p.promises[0].date = "2027-06-01"; })).toContain("after 2027-04-02");
    expect(edit((p) => { p.pieces[0].after = ["load"]; })).toContain("rests on itself");
    expect(edit((p) => { p.pieces[0].ways[0].days = -1; })).toContain("number from 0");
    expect(edit((p) => { p.pieces[0].ways[0].days = "3"; })).toContain("needs a number");
    expect(edit((p) => { p.pieces[0].ways[0].kind = "quick"; })).toContain("exactly one proper way");
    expect(edit((p) => { p.pieces[1].id = "apart"; })).toContain("used twice");
    expect(edit((p) => { p.buildDays = 0; })).toContain("Build days a week");
    expect(edit((p) => { p.until = "2028-01-01"; })).toContain("at most 26 weeks");
  });
});

it("answers the largest plan it accepts without a long wait", () => {
  let worst = 0;
  for (let seed = 1; seed <= 12; seed++) {
    let s = seed * 7919;
    const r = (n: number) => (s = (s * 48271) % 2147483647) % n;
    const plan: Plan = {
      from: "2027-01-04", until: addWorkdays("2027-01-04", LIMITS.weeks * 5), buildDays: 2 + r(4), support: 0.1,
      pieces: Array.from({ length: LIMITS.pieces }, (_, i) => ({ id: `p${i}`, name: `p${i}`, words: [], after: i > 3 && r(2) ? [`p${r(i)}`] : [], ways: [
        { id: "a", kind: "proper", label: "a", days: 3 + r(9), load: 0, undo: 0, undoPer: 0 },
        { id: "b", kind: "quick", label: "b", days: 1 + r(4), load: r(3) / 10, undo: 2 + r(6), undoPer: r(2) },
        { id: "c", kind: "hand", label: "c", days: r(2), load: r(6) / 10, undo: 3 + r(5), undoPer: 0 }] })),
      promises: Array.from({ length: LIMITS.promises }, (_, i) => ({ id: `c${i}`, customer: `c${i}`, date: addWorkdays("2027-01-04", 10 + r(100)),
        worth: 1000 * (1 + r(99)), signed: r(3) === 0, needs: [0, 1, 2].map((k) => ({ piece: `p${(r(4) + k * 5) % 14}` })) })),
    };
    expect(checkPlan(plan).errors).toEqual([]);
    const t = performance.now();
    solve(plan);
    for (const a of options(plan)) expect(solve(a.plan)).not.toBeNull();
    worst = Math.max(worst, performance.now() - t);
  }
  expect(worst).toBeLessThan(5000);
}, 60000);
