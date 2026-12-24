import { describe, expect, it } from "vitest";
import { cumulative, makePlan, nodeAt } from "./plan.js";
import { proportional, spread } from "./spread.js";

/** One row per line: [office, program, class, {month: amount}, {month: held}] */
function plan(rows, allotments = {}, closed = 0) {
  const flat = (at) => rows.map((r) => Array.from({ length: 12 }, (_, m) => r[at]?.[m] ?? 0));
  return makePlan({
    lines: rows.map((r) => r.slice(0, 3)),
    values: flat(3),
    obligated: flat(4),
    committed: rows.map(() => Array(12).fill(0)),
    allotments,
    closed,
  });
}
const noLocks = (p) => new Uint8Array(p.values.length);
const run = (p, path, period, target, locks = noLocks(p)) => spread(p, p.values, locks, nodeAt(p, path), period, target);
const row = (result, line = 0) => Array.from(result.values.slice(line * 12, line * 12 + 12));
const at = (result, months, line = 0) => months.map((m) => row(result, line)[m]);

describe("spreading a total by hand-worked cases", () => {
  it("keeps the shape when nothing is held: 100/200/300 to 300", () => {
    const r = run(plan([["A", "p", "c", { 0: 100, 1: 200, 2: 300 }]]), [], "FY", 300);
    expect(at(r, [0, 1, 2])).toEqual([50, 100, 150]);
    expect(r).toMatchObject({ ok: true, changed: 3, movedByHeld: 0, tight: [] });
  });

  it("stops at held money and takes the 40 it missed from the rest", () => {
    // Half of 100 is 50, but 90 is held. 210 remains for 200 and 300: 84 and 126.
    const r = run(plan([["A", "p", "c", { 0: 100, 1: 200, 2: 300 }, { 0: 90 }]]), [], "FY", 300);
    expect(at(r, [0, 1, 2])).toEqual([90, 84, 126]);
    expect(r).toMatchObject({ movedByHeld: 40, heldCells: 1 });
  });

  it("foots to the dollar when the split is not even", () => {
    const r = run(plan([["A", "p", "c", { 0: 100, 1: 100, 2: 100 }]]), [], "FY", 200);
    expect(at(r, [0, 1, 2])).toEqual([67, 67, 66]);
  });

  it("holds a middle quarter line and moves the rest later", () => {
    // Even split is 250 each, 500 by June. The June line is 400: 200, 200, then 350.
    const p = plan([["A", "p", "c", { 3: 300, 6: 300, 9: 300 }]], { A: [1000, 1000, 400, 1000] });
    const r = run(p, ["A"], "FY", 750);
    expect(at(r, [3, 6, 9])).toEqual([200, 200, 350]);
    expect(r.tight).toEqual([{ office: "A", quarter: 2 }]);
    expect(r.against).toBe(1);
  });

  it("holds two quarter lines at once", () => {
    const p = plan([["A", "p", "c", { 3: 300, 6: 300, 9: 300 }]], { A: [1000, 150, 400, 1000] });
    expect(at(run(p, ["A"], "FY", 750), [3, 6, 9])).toEqual([150, 250, 350]);
  });

  it("one office's quarter line pushes money to the other office, not past the line", () => {
    const p = plan([["A", "p", "c", { 0: 100 }], ["B", "p", "c", { 0: 100 }]], { A: [120, 120, 120, 120], B: [500, 500, 500, 500] });
    const r = run(p, [], "FY", 300);
    expect([r.values[0], r.values[12]]).toEqual([120, 180]);
  });

  it("counts money outside the selection against the quarter line", () => {
    const p = plan([["A", "p", "c", { 0: 100 }], ["A", "q", "c", { 0: 70 }]], { A: [200, 200, 200, 200] });
    expect(run(p, ["A", "p"], "FY", 131)).toMatchObject({ ok: false, code: "ceiling", reachable: 130 });
    expect(run(p, ["A", "p"], "FY", 130).values[0]).toBe(130);
  });

  it("leaves closed months and locked cells alone", () => {
    const p = plan([["A", "p", "c", { 0: 100, 1: 100, 2: 100 }]], {}, 1);
    const locks = noLocks(p);
    locks[1] = 1;
    expect(at(run(p, [], "FY", 240, locks), [0, 1, 2])).toEqual([100, 100, 40]);
  });

  it("splits evenly over open months when all are zero", () => {
    expect(row(run(plan([["A", "p", "c", {}]], {}, 9), [], "FY", 100)).slice(9)).toEqual([34, 33, 33]);
  });

  it("gives a real number when only empty cells are left to share", () => {
    for (let held = 1; held < 400; held++) {
      const r = run(plan([["A", "p", "c", { 0: 977, 1: 0 }, { 0: held }]]), [], "M0", held);
      const both = run(plan([["A", "p", "c", { 0: 977, 1: 0 }, { 0: held }]], {}, 0), [], "Q1", held);
      expect([r.values[0], both.values[0], both.values[1]]).toEqual([held, held, 0]);
    }
  });

  it("touches only the period that was typed into", () => {
    const p = plan([["A", "p", "c", { 0: 100, 3: 100, 4: 300 }]]);
    expect(at(run(p, [], "Q2", 200), [0, 3, 4])).toEqual([100, 50, 150]);
    expect(at(run(p, [], "M4", 10), [0, 3, 4])).toEqual([100, 100, 10]);
  });
});

describe("refusals name a number that works", () => {
  const p = plan([["A", "p", "pay", { 0: 100, 1: 100 }, { 0: 100, 1: 80 }], ["A", "p", "travel", { 1: 50 }, { 1: 5 }]], {}, 1);

  it("below held money: the lowest total and what holds it", () => {
    const r = run(p, ["A"], "FY", 184);
    expect(r).toMatchObject({ ok: false, code: "floor", reachable: 185 });
    expect(r.holders[0]).toMatchObject({ line: 0, amount: 180 });
    expect(run(p, ["A"], "FY", 185).ok).toBe(true);
  });

  it("a closed month cannot be typed into", () => {
    expect(run(p, ["A"], "M0", 90)).toMatchObject({ ok: false, code: "nothing-open" });
  });

  it("a negative total is refused", () => {
    expect(run(p, ["A"], "FY", -1)).toMatchObject({ ok: false, code: "floor" });
  });
});

describe("an office already over its allotment", () => {
  const p = plan([["A", "p", "c", { 0: 500 }], ["A", "q", "c", { 0: 500 }]], { A: [900, 900, 900, 900] });
  it("may cut one program without curing the whole breach", () => {
    const r = run(p, ["A", "p"], "FY", 450);
    expect(r).toMatchObject({ ok: true, stillOver: true });
    expect(r.values[0]).toBe(450);
  });
  it("may not go further over", () => {
    expect(run(p, ["A", "p"], "FY", 501)).toMatchObject({ ok: false, code: "ceiling", reachable: 500 });
  });
});

it("the plain proportional spread shows what goes wrong", () => {
  const p = plan([["A", "p", "c", { 0: 100, 1: 200, 2: 300 }, { 0: 100, 1: 150 }]], {}, 1);
  expect(Array.from(proportional(p, p.values, nodeAt(p, []), "FY", 300).slice(0, 3))).toEqual([50, 100, 150]);
});

describe("400 random plans", () => {
  let seed = 7;
  const random = () => ((seed = (seed * 48271) % 2147483647) / 2147483647);
  const int = (n) => Math.floor(random() * n);

  it("every accepted spread foots, respects every limit, and is as even as the limits allow", () => {
    let accepted = 0;
    let capped = 0;
    for (let round = 0; round < 400; round++) {
      const rows = Array.from({ length: 6 }, (_, i) => {
        const v = Array.from({ length: 12 }, () => (random() < 0.1 ? 0 : 100_000 + int(900_000)));
        return [i < 3 ? "A" : "B", `p${i}`, "c", v, v.map((x) => (random() < 0.4 ? Math.floor(x * random()) : 0))];
      });
      const bare = plan(rows);
      const allotments = Object.fromEntries(
        [...cumulative(bare, bare.values)].map(([o, c]) => [o, c.map((x) => Math.round(x * (0.8 + random() * 0.4)))]),
      );
      const p = plan(rows, allotments, int(4));
      const locks = noLocks(p).map(() => (random() < 0.1 ? 1 : 0));
      const total = p.values.reduce((a, b) => a + b, 0);
      const target = Math.round(total * (0.6 + random() * 0.5));
      const r = run(p, [], "FY", target, locks);
      if (!r.ok) {
        const retry = run(p, [], "FY", r.reachable, locks);
        expect(retry.ok).toBe(true);
        const beyond = r.code === "floor" ? r.reachable - 1 : r.reachable + 1;
        expect(run(p, [], "FY", beyond, locks).ok).toBe(false);
        continue;
      }
      accepted++;
      expect(r.values.reduce((a, b) => a + b, 0)).toBe(target);
      const before = cumulative(p, p.values);
      const after = cumulative(p, r.values);
      for (const [office, limits] of Object.entries(allotments))
        limits.forEach((limit, q) => expect(after.get(office)[q]).toBeLessThanOrEqual(r.stillOver ? Math.max(limit, before.get(office)[q]) : limit));
      p.values.forEach((v, i) => {
        if (i % 12 < p.closed || locks[i]) expect(r.values[i]).toBe(v);
        else expect(r.values[i]).toBeGreaterThanOrEqual(p.obligated[i]);
      });
      if (r.stillOver) continue;
      // Cells not stopped by held money share one ratio per office and quarter. The ratio may only
      // rise from one quarter to a later one where the quarter line between them is used up.
      const ratios = {};
      p.values.forEach((v, i) => {
        if (!v || i % 12 < p.closed || locks[i] || r.values[i] <= p.obligated[i] + 1) return;
        const key = p.lines[Math.floor(i / 12)][0];
        (ratios[key] ??= [[], [], [], []])[Math.floor((i % 12) / 3)].push(r.values[i] / v);
      });
      for (const [office, quarters] of Object.entries(ratios)) {
        let last = null;
        quarters.forEach((list, q) => {
          if (!list.length) return;
          expect(Math.max(...list) - Math.min(...list)).toBeLessThan(1e-4);
          if (last) {
            expect(list[0] - last.ratio).toBeGreaterThan(-1e-4);
            if (list[0] - last.ratio > 1e-4) {
              capped++;
              const used = [0, 1, 2].some((k) => k >= last.q && k < q && after.get(office)[k] === allotments[office][k]);
              expect(used).toBe(true);
            }
          }
          last = { ratio: list[0], q };
        });
      }
    }
    expect(accepted).toBeGreaterThan(100);
    expect(capped).toBeGreaterThan(20);
  });
});

it("spreads over 5,000 lines well inside one second", () => {
  const rows = Array.from({ length: 5000 }, (_, i) => [`O${i % 10}`, `p${i}`, "c", Array(12).fill(1000 + i), Array(12).fill(i % 3 ? 0 : 900)]);
  rows.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  const p = plan(rows);
  const start = performance.now();
  expect(run(p, [], "FY", Math.round(p.values.reduce((a, b) => a + b, 0) * 0.9)).ok).toBe(true);
  expect(performance.now() - start).toBeLessThan(1000);
});
