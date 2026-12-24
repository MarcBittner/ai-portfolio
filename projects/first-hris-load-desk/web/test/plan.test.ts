import { describe, expect, it } from "vitest";
import { solve, type Need } from "../src/core/plan";

const need = (id: string, size: number, holdLimit: number, qs: [number, number, number][], shared: string[] = [], partner = 60): Need => ({
  id, size, holdLimit, partner, fixed: { people: 0, payroll: 0, partner: 0 }, shared,
  units: qs.map(([people, payroll, own], i) => ({ person: `${id}${i}`, cost: { people, payroll, partner: own } })),
});
const go = (needs: Need[], people: number, payroll: number, shared = new Map<string, number>()) => {
  const s = solve(needs, { people, payroll }, shared, 20);
  return { loads: s.loads, in: s.picks.map((p) => p.id).sort(), held: s.picks.flatMap((p) => p.hold).sort(), exact: s.exact };
};

describe("which divisions to finish before the freeze", () => {
  it("takes the many small ones over the first big one when time is short", () => {
    // 60 payroll minutes: A alone brings 10 people, B and C together bring 14.
    expect(go([need("A", 10, 0, [[0, 60, 0]]), need("B", 7, 0, [[0, 30, 0]]), need("C", 7, 0, [[0, 30, 0]])], 0, 60)).toMatchObject({ loads: 14, in: ["B", "C"] });
  });
  it("holds one person out when that makes room for another division", () => {
    // Answering both costs 40 + 30 = 70 of 50. Holding one person of A costs 20, so 20 + 30 = 50 fits and loads 9 + 7.
    expect(go([need("A", 10, 1, [[0, 40, 0]]), need("B", 7, 0, [[0, 30, 0]])], 0, 50)).toMatchObject({ loads: 16, in: ["A", "B"], held: ["A0"] });
  });
  it("does not hold anyone out when there is time to ask", () => {
    expect(go([need("A", 10, 1, [[0, 40, 0]]), need("B", 7, 0, [[0, 30, 0]])], 0, 70)).toMatchObject({ loads: 17, held: [] });
  });
  it("keeps to the limit on people held out", () => {
    expect(go([need("A", 10, 0, [[0, 40, 0]])], 0, 30).in).toEqual([]);
  });
  it("one division's partner cannot answer for another", () => {
    expect(go([need("A", 5, 0, [[0, 0, 70]]), need("B", 5, 0, [], [], 500)], 0, 0).in).toEqual(["B"]);
  });
  it("pays once for a question two divisions wait on", () => {
    const shared = new Map([["S", 15]]);
    expect(go([need("A", 5, 0, [], ["S"]), need("B", 6, 0, [], ["S"])], 15, 0, shared)).toMatchObject({ loads: 11, in: ["A", "B"] });
    expect(go([need("A", 5, 0, [], ["S"]), need("B", 6, 0, [], ["S"])], 14, 0, shared)).toMatchObject({ loads: 0, in: [] });
  });

  it("agrees with trying every combination, 300 random weeks", () => {
    let seed = 7;
    const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
    for (let round = 0; round < 300; round++) {
      const shared = new Map([["S", 15]]);
      const needs = Array.from({ length: 4 }, (_, d) =>
        need(`D${d}`, 4 + rnd(12), rnd(3), Array.from({ length: rnd(4) }, () => [rnd(3) * 20, rnd(4) * 15, rnd(3) * 25] as [number, number, number]), rnd(3) === 0 ? ["S"] : []));
      const people = rnd(8) * 15, payroll = rnd(9) * 15;
      let best = 0;
      const walk = (i: number, p: number, y: number, loads: number, s: boolean) => {
        if (p + (s ? 15 : 0) > people || y > payroll) return;
        if (i === needs.length) { best = Math.max(best, loads); return; }
        walk(i + 1, p, y, loads, s);
        const n = needs[i];
        for (let mask = 0; mask < 1 << n.units.length; mask++) {
          let a = 0, b = 0, c = 0, h = 0;
          n.units.forEach((u, k) => { if (mask & (1 << k)) { h++; b += 20; } else { a += u.cost.people; b += u.cost.payroll; c += u.cost.partner; } });
          if (h <= n.holdLimit && c <= n.partner) walk(i + 1, p + a, y + b, loads + n.size - h, s || n.shared.length > 0);
        }
      };
      walk(0, 0, 0, 0, false);
      const got = go(needs, people, payroll, shared);
      expect([round, got.loads, got.exact]).toEqual([round, best, true]);
    }
  });

  it("stays quick on a large, messy company, keeps within the time, and says the plan may not be the best", () => {
    const needs = Array.from({ length: 40 }, (_, d) => need(`D${d}`, 50, 5, Array.from({ length: 15 }, (_, i) => [((d + i) % 4) * 10, ((d * i) % 5) * 10, 5] as [number, number, number]), [], 90));
    const s = solve(needs, { people: 1200, payroll: 1200 }, new Map(), 20);
    expect(s.exact).toBe(false);
    expect(s.loads).toBeGreaterThan(0);
    expect(s.people).toBeLessThanOrEqual(1200);
    expect(s.payroll).toBeLessThanOrEqual(1200);
  }, 5000);
});
