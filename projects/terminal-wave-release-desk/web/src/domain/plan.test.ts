import { describe, expect, it } from "vitest";
import { type PlanInput, type Wave, confirmedFrom, explainCell, planWithPins, reserveFor, solve } from "./plan";

const wave = (id: string, needs: Record<string, number>, over: Partial<Wave> = {}): Wave => ({
  id, unit: "", needs, merchants: 10, confirmed: 10, certifiedWeek: 1, promisedWeek: 1,
  closedWeeks: [], delayCost: 1000, missCost: 5000, ...over,
});
const input = (waves: Wave[], supply: Record<string, number[]>, over: Partial<PlanInput> = {}): PlanInput => ({
  waves, supply, models: { P60: { swapsPerWeek: 0, reserve: 10 } }, stagingPerWeek: 100,
  confirmShare: 0.95, confirmPace: 5, ...over,
});
const at = (...pairs: [number, number][]) => { const a = Array(9).fill(0); pairs.forEach(([w, n]) => (a[w] = n)); return a; };

describe("swap reserve", () => {
  // Poisson(2): P(<=4)=0.9473, P(<=5)=0.9834, P(<=6)=0.9955
  it("is the smallest stock that covers the chosen share of resupply periods", () => {
    expect(reserveFor(1, 2, 0.9)).toBe(4);
    expect(reserveFor(1, 2, 0.95)).toBe(5);
    expect(reserveFor(1, 2, 0.99)).toBe(6);
    expect(reserveFor(0, 3, 0.95)).toBe(0);
  });
  it("still works for a very large estate", () => {
    const r = reserveFor(1000, 4, 0.95);
    expect(r).toBeGreaterThan(4090);
    expect(r).toBeLessThan(4120);
  });
});

describe("solve", () => {
  it("never takes the swap reserve for a wave", () => {
    expect(solve(input([wave("A", { P60: 40 })], { P60: at([1, 50]) }))!.weeks).toEqual({ A: 1 });
    expect(solve(input([wave("A", { P60: 41 })], { P60: at([1, 50], [4, 1]) }))!.weeks).toEqual({ A: 4 });
  });

  it("gives scarce stock to the wave that costs more to delay, not the first in the list", () => {
    const p = solve(input([wave("Cheap", { P60: 40 }, { delayCost: 500 }), wave("Dear", { P60: 40 }, { delayCost: 2000 })], { P60: at([1, 50], [3, 40]) }))!;
    expect(p.weeks).toEqual({ Cheap: 3, Dear: 1 });
    expect(p.cost).toBe(1000);
  });

  it("holds the dear wave when two smaller ones together cost more", () => {
    const p = solve(input([
      wave("Big", { P60: 40 }, { delayCost: 1500 }),
      wave("S1", { P60: 20 }, { delayCost: 1000 }),
      wave("S2", { P60: 20 }, { delayCost: 1000 }),
    ], { P60: at([1, 50], [2, 40]) }))!;
    expect(p.weeks).toEqual({ Big: 2, S1: 1, S2: 1 });
  });

  it("takes swaps off the shelf every week", () => {
    const models = { P60: { swapsPerWeek: 5, reserve: 10 } };
    // week 2: 50 - 5 - 10 = 35
    expect(solve(input([wave("A", { P60: 35 }, { certifiedWeek: 2 })], { P60: at([1, 50]) }, { models }))!.weeks.A).toBe(2);
    expect(solve(input([wave("A", { P60: 36 }, { certifiedWeek: 2 })], { P60: at([1, 50]) }, { models }))!.weeks.A).toBeNull();
  });

  it("respects closed weeks and the staging limit, swaps included", () => {
    const models = { P60: { swapsPerWeek: 10, reserve: 0 } };
    const p = solve(input([wave("A", { P60: 60 }), wave("B", { P60: 40 }, { delayCost: 10, closedWeeks: [2] })], { P60: at([1, 900]) }, { models }))!;
    expect(p.weeks).toEqual({ A: 1, B: 3 });
  });

  it("matches brute force on random small cases", () => {
    let seed = 7;
    const rnd = (n: number) => (seed = (seed * 1103515245 + 12345) % 2147483648) % n;
    for (let k = 0; k < 60; k++) {
      const waves = ["A", "B", "C"].map((id) => wave(id, { P60: 10 + rnd(40), C20: rnd(30) }, {
        delayCost: 100 * rnd(20), missCost: 1000 * rnd(8), promisedWeek: 1 + rnd(4), certifiedWeek: 1 + rnd(3), closedWeeks: [1 + rnd(8)],
      }));
      const inp = input(waves, { P60: at([1, rnd(90)], [4, rnd(60)]), C20: at([1, rnd(60)], [6, rnd(40)]) }, {
        models: { P60: { swapsPerWeek: 3, reserve: 8 }, C20: { swapsPerWeek: 1, reserve: 3 } }, stagingPerWeek: 70,
      });
      expect(solve(inp)!.cost).toBe(brute(inp));
    }
  });
});

function brute(inp: PlanInput): number {
  let best = Infinity;
  const [a, b, c] = inp.waves;
  for (let x = 1; x <= 9; x++) for (let y = 1; y <= 9; y++) for (let z = 1; z <= 9; z++) {
    const put = [[a, x], [b, y], [c, z]] as [Wave, number][];
    let ok = true, cost = 0;
    for (const [w, k] of put) {
      if (k === 9) cost += w.missCost + (9 - w.promisedWeek) * w.delayCost;
      else {
        cost += Math.max(0, k - w.promisedWeek) * w.delayCost;
        if (w.closedWeeks.includes(k) || k < w.certifiedWeek) ok = false;
      }
    }
    for (let k = 1; k <= 8 && ok; k++) {
      const now = put.filter(([, q]) => q === k).map(([w]) => w);
      if (now.reduce((s, w) => s + w.needs.P60 + w.needs.C20, 0) > 70 - 4) ok = false;
      for (const [m, sw, res] of [["P60", 3, 8], ["C20", 1, 3]] as const) {
        if (!now.some((w) => w.needs[m] > 0)) continue;
        const have = inp.supply[m].slice(1, k + 1).reduce((s, n) => s + n, 0) - sw * (k - 1);
        const gone = put.filter(([, q]) => q <= k).reduce((s, [w]) => s + w.needs[m], 0);
        if (have - gone < res) ok = false;
      }
    }
    if (ok) best = Math.min(best, cost);
  }
  return best;
}

describe("merchants must confirm before terminals leave", () => {
  it("works out the first week with enough confirmations", () => {
    // 40 merchants at 95% = 38 needed; 22 confirmed, 16 short, 5 a week = 4 weeks
    expect(confirmedFrom(wave("A", {}, { merchants: 40, confirmed: 22 }), 0.95, 5)).toBe(5);
    expect(confirmedFrom(wave("A", {}, { merchants: 40, confirmed: 38 }), 0.95, 5)).toBe(1);
    expect(confirmedFrom(wave("A", {}, { merchants: 40, confirmed: 22 }), 0.95, 0)).toBe(Infinity);
  });
});

describe("promises", () => {
  const inp = input([wave("Cheap", { P60: 40 }, { delayCost: 500 }), wave("Dear", { P60: 40 }, { delayCost: 2000 })], { P60: at([1, 50], [3, 40]) });
  it("prices an override and names who pays for it", () => {
    const e = explainCell(inp, planWithPins(inp, {}), "Cheap", 1);
    expect(e.reasons[0]).toMatchObject({ kind: "stock", model: "P60", short: 40 });
    expect(e.reasons[0].text).toContain("Dear");
    expect(e.whatIf).toMatchObject({ extraCost: 3000, moved: [{ id: "Dear", from: 1, to: 3 }] });
  });
  it("offers no override where no plan can work", () => {
    const e = explainCell(input([wave("A", { P60: 41 })], { P60: at([1, 50]) }), planWithPins(input([wave("A", { P60: 41 })], { P60: at([1, 50]) }), {}), "A", 1);
    expect(e.whatIf).toBeNull();
    expect(e.reasons[0].short).toBe(1);
  });
  it("names the lock when only a lock is in the way", () => {
    expect(explainCell(inp, planWithPins(inp, { Cheap: 1 }), "Dear", 1)).toMatchObject({ whatIf: null, locks: ["Cheap"] });
  });
  it("reports a promise that can no longer be kept instead of breaking the reserve", () => {
    const later = { ...inp, supply: { P60: at([1, 30], [3, 80]) } };
    const p = planWithPins(later, { Cheap: 1 });
    expect(p.broken).toEqual(["Cheap"]);
    expect(p.weeks).toEqual({ Cheap: 3, Dear: 3 });
  });
});

it("solves ten waves over eight weeks quickly", () => {
  const waves = Array.from({ length: 10 }, (_, i) => wave(`W${i}`, { P60: 20 + i * 3 }, { delayCost: 500 + 90 * i, promisedWeek: 1 + (i % 3) }));
  const t = performance.now();
  const p = solve(input(waves, { P60: at([1, 80], [3, 60], [5, 90], [7, 80]) }))!;
  expect(performance.now() - t).toBeLessThan(3000);
  expect(Object.keys(p.weeks)).toHaveLength(10);
});

it("stops in time on a set too hard to search in full, and says the plan is not proven", () => {
  const waves = Array.from({ length: 10 }, (_, i) => wave(`W${i}`, { P60: 20 + ((i * 7) % 11), C20: 18 + ((i * 5) % 13) }, { delayCost: 1000 + 17 * i, missCost: 9000 }));
  const models = { P60: { swapsPerWeek: 6, reserve: 25 }, C20: { swapsPerWeek: 5, reserve: 20 } };
  const inp = input(waves, { P60: at([1, 121], [5, 120]), C20: at([1, 100], [4, 80]) }, { models, stagingPerWeek: 170 });
  const t = performance.now();
  const p = solve(inp)!;
  expect(p.exact).toBe(false);
  expect(performance.now() - t).toBeLessThan(1500);
});

it("plans a wave whatever its name is", () => {
  for (const id of ["constructor", "__proto__"]) {
    const p = solve(input([wave(id, { P60: 40 })], { P60: at([1, 50]) }))!;
    expect(Object.entries(p.weeks)).toEqual([[id, 1]]);
  }
});
