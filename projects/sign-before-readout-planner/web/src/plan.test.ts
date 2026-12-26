import { describe, expect, it } from "vitest";
import { addWeeks, faults, slip, type Inputs, type System } from "./model";
import { solve, type Plan } from "./plan";

const MONDAY = "2027-01-04";
const at = (w: number) => addWeeks(MONDAY, w);
export const sys = (over: Partial<System> = {}): System => ({
  name: "A", need: "launch", lead: 0, gated: false, choose: 4, build: 10, validate: 4, train: 2, after: [],
  licence: 100_000, services: 160_000, exitFee: null, stopgap: "", stopgapCost: 0, stopgapWeeks: 0, loss: 0, ...over,
});
const inputs = (systems: System[], over: Partial<Inputs> = {}): Inputs => ({
  dates: { lock: at(26), readout: at(30), submission: at(31), inspection: at(32), approval: at(33), launch: at(40), sox: at(40) },
  chance: 0.6, seats: 1, seatPrice: 50_000, systems, forced: {}, ...over,
});
const go = (x: Inputs) => { expect(faults(x, MONDAY)).toEqual([]); return solve(x, MONDAY); };
const row = (p: Plan, name: string) => p.rows.find((r) => r.name === name)!;

// Worked on paper: live 40, train from 38, validate from 34, build and sign 24, choose from 20.
// 6 of the 16 paid weeks fall before the result in week 30, so 60,000 of services is spent by then.
describe("one system needed only after a good result", () => {
  const gated = (over: Partial<System>, p = 0.6) =>
    go(inputs([sys({ gated: true, exitFee: 20_000, stopgapWeeks: 52, ...over })], { chance: p }));

  it("puts each step on its last safe Monday", () => {
    expect(row(gated({ stopgapCost: 90_000 }), "A")).toMatchObject({ choose: 20, sign: 24, build: 24, validate: 34, train: 38, live: 40, late: 0 });
  });
  it("prices signing, the exit clause and waiting", () => {
    const o = row(gated({ stopgapCost: 10_000 }), "A").options;
    expect(o.sign!.cost).toBeCloseTo(0.4 * 160_000);
    expect(o.exit!.cost).toBeCloseTo(20_000 + 0.4 * 60_000);
    expect(o.wait!.cost).toBeCloseTo(0.6 * 6 * 10_000);
  });
  it("waits when a cheap stopgap covers the gap", () => {
    const r = row(gated({ stopgapCost: 10_000 }), "A");
    expect(r).toMatchObject({ choice: "wait", sign: 30, late: 6, lossIfFail: 0 });
  });
  it("buys the exit clause when waiting is dear", () => {
    expect(row(gated({ stopgapCost: 20_000 }), "A")).toMatchObject({ choice: "exit", sign: 24, lossIfFail: 80_000 });
  });
  it("signs plainly when the vendor refuses the clause", () => {
    expect(row(gated({ stopgapCost: 20_000, exitFee: null }), "A")).toMatchObject({ choice: "sign", lossIfFail: 160_000 });
  });
  it("signs plainly when success is likely", () => {
    expect(row(gated({ stopgapCost: 10_000 }, 0.9), "A").choice).toBe("sign");
  });
  it("charges the full loss once the stopgap runs out", () => {
    const o = row(gated({ stopgapCost: 10_000, stopgapWeeks: 2, loss: 100_000 }), "A").options;
    expect(o.wait!.cost).toBeCloseTo(0.6 * (2 * 10_000 + 4 * 100_000));
  });
  it("keeps the reader's own choice and says what it costs", () => {
    const x = inputs([sys({ gated: true, exitFee: 20_000, stopgapCost: 10_000, stopgapWeeks: 52 })], { forced: { A: "sign" } });
    const p = go(x);
    expect(row(p, "A").choice).toBe("sign");
    expect(p.cost).toBeCloseTo(64_000);
    expect(p.freeCost).toBeCloseTo(36_000);
  });
  it("asks for nothing early when the last safe day is after the result", () => {
    const p = go(inputs([sys({ gated: true, exitFee: 1 })], { dates: { ...inputs([]).dates, launch: at(50) } }));
    expect(row(p, "A")).toMatchObject({ choice: "after", sign: 34, lossIfFail: 0 });
    expect(p.cost).toBe(0);
  });
});

describe("one validation lead for two systems", () => {
  const two = [sys({ name: "A" }), sys({ name: "B", validate: 6, licence: 900_000 })];
  it("moves one of them earlier instead of overlapping", () => {
    const p = go(inputs(two));
    // B holds more money, so it keeps the late slot 32 to 38 and A validates 28 to 32.
    expect(row(p, "B")).toMatchObject({ validate: 32, sign: 22 });
    expect(row(p, "A")).toMatchObject({ validate: 28, sign: 18, why: { kind: "seat", name: "B" } });
  });
  it("needs no early signing with two leads", () => {
    const p = go(inputs(two, { seats: 2 }));
    expect([row(p, "A").sign, row(p, "B").sign]).toEqual([24, 22]);
  });
});

it("moves a system ahead of the one that needs it", () => {
  const p = go(inputs([sys({ name: "Base", validate: 0 }), sys({ name: "Top", after: ["Base"] })]));
  expect(row(p, "Top").build).toBe(24);
  expect(row(p, "Base")).toMatchObject({ live: 24, sign: 12, why: { kind: "after", name: "Top" } });
});

it("makes a waiting system hold back the one built on it", () => {
  const x = inputs([sys({ name: "Base", validate: 0, gated: true, need: "launch" }), sys({ name: "Top", gated: true, after: ["Base"], loss: 1000 })], { forced: { Base: "wait" } });
  const p = go(x);
  // Base signs 30, live 42; Top builds 42, live 58, 18 weeks late. Base itself is 2 weeks late at no cost.
  expect(row(p, "Top")).toMatchObject({ live: 58, late: 18 });
  expect(p.cost).toBeCloseTo(0.6 * 18 * 1000);
});

it("says how late a system is when its last safe day has passed", () => {
  const p = go(inputs([sys({ loss: 5_000 })], { dates: { ...inputs([]).dates, launch: at(33) }, }));
  expect(row(p, "A").late).toBe(0);
  const q = go(inputs([sys({ loss: 5_000, lead: 24 })]));
  expect(row(q, "A")).toMatchObject({ choose: 0, live: 20, late: 4, choice: "regardless" });
  expect(q.cost).toBeCloseTo(20_000);
});

it("a trial delay moves the trial dates and leaves the SOX date", () => {
  const d = slip(inputs([]).dates, 12);
  expect(d.readout).toBe(at(42));
  expect(d.sox).toBe(at(40));
});

describe("against slow independent checks", () => {
  let seed = 7;
  const rnd = (n: number) => (seed = (seed * 1103515245 + 12345) % 2147483648) % n;
  const few = (n: number, gated: boolean) => Array.from({ length: n }, (_, i) => sys({
    name: "S" + i, need: rnd(2) ? "sox" : "launch", lead: rnd(4), gated: gated && rnd(2) === 0, choose: rnd(2), build: rnd(3) + 1,
    validate: rnd(3), train: rnd(2), after: i && rnd(3) === 0 ? ["S" + rnd(i)] : [], loss: rnd(9) * 10, stopgapCost: rnd(5), stopgapWeeks: rnd(3),
    exitFee: rnd(2) ? rnd(50) : null, licence: rnd(100), services: rnd(100),
  }));
  const tight = (systems: System[], seats: number) => inputs(systems, {
    seats, dates: { lock: at(2), readout: at(3), submission: at(4), inspection: at(5), approval: at(6), launch: at(7), sox: at(5) } });

  it("no plan breaks a rule", () => {
    for (let k = 0; k < 300; k++) {
      const x = tight(few(5, true), 1 + rnd(2));
      const p = go(x);
      for (const s of x.systems) {
        const r = row(p, s.name);
        expect(r.choose).toBeGreaterThanOrEqual(0);
        expect(r.sign - r.choose).toBeGreaterThanOrEqual(s.choose);
        expect(r.build).toBeGreaterThanOrEqual(r.sign);
        expect(r.validate - r.build).toBeGreaterThanOrEqual(s.build);
        expect(r.train - r.validate).toBeGreaterThanOrEqual(s.validate);
        expect(r.live - r.train).toBe(s.train);
        if (r.choice === "wait") expect(r.sign).toBeGreaterThanOrEqual(3);
        for (const a of s.after) expect(row(p, a).live).toBeLessThanOrEqual(r.build);
      }
      for (let w = 0; w < 60; w++)
        expect(x.systems.filter((s) => row(p, s.name).validate <= w && w < row(p, s.name).validate + s.validate).length).toBeLessThanOrEqual(x.seats);
    }
  });

  it("finds the cheapest lateness that trying every start week finds", () => {
    for (let k = 0; k < 60; k++) {
      const x = tight(few(3, false), 1);
      const N = 16;
      let best = Infinity;
      const live: number[] = [], used = new Set<number>();
      const cost = (s: System, l: number) => {
        const late = Math.max(0, l - ((s.need === "sox" ? 5 : 7) - s.lead));
        return Math.min(late, s.stopgapWeeks) * s.stopgapCost + Math.max(0, late - s.stopgapWeeks) * s.loss;
      };
      const walk = (i: number, sum: number) => {
        if (sum >= best) return;
        if (i === 3) { best = sum; return; }
        const s = x.systems[i];
        const from = Math.max(s.choose, ...s.after.map((a) => live[+a.slice(1)])) + s.build;
        for (let v = from; v < N; v++) {
          const mine = Array.from({ length: s.validate }, (_, j) => v + j);
          if (mine.some((w) => used.has(w))) continue;
          mine.forEach((w) => used.add(w));
          live[i] = v + s.validate + s.train;
          walk(i + 1, sum + cost(s, live[i]));
          mine.forEach((w) => used.delete(w));
        }
      };
      walk(0, 0);
      expect(go(x).cost).toBeCloseTo(best);
    }
  });
});
