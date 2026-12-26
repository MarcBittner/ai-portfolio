import { expect, it } from "vitest";
import { addWeeks, slip, type Inputs } from "./model";
import { solve } from "./plan";
import { sample } from "./sample";
import { decision, note, whyChoice, whyDate } from "./words";

const MONDAY = "2027-01-04";
const x = sample(MONDAY);
const early: Inputs = { ...x, dates: slip(x.dates, -8) };

it("does not call the signing day of a late system safe, and names what holds it up", () => {
  const p = solve(early, MONDAY);
  const late = p.rows.filter((r) => r.late > 0);
  expect(late.map((r) => r.name)).toEqual(["Finance system (ERP)", "Field force CRM with sample tracking"]);
  for (const r of late) {
    const s = early.systems.find((y) => y.name === r.name)!;
    expect(whyChoice(r, s, early)).not.toContain("safe");
    expect(whyDate(r, s, MONDAY)).toContain("The validation lead is busy with");
  }
});

it("names only a system that really is validated right before the late one", () => {
  const p = solve(early, MONDAY);
  for (const r of p.rows) {
    if (r.why.kind !== "late" || !r.why.name) continue;
    const name = r.why.name;
    const b = p.rows.find((o) => o.name === name)!;
    expect(b.validate + early.systems.find((s) => s.name === name)!.validate).toBe(r.validate);
  }
});

it("plans for success once the result is in", () => {
  const past: Inputs = { ...early, dates: { ...slip(x.dates, -31), sox: x.dates.sox } };
  const p = solve(past, MONDAY);
  expect(p.readout).toBe(0);
  expect(p.lossIfFail).toBe(0);
  // The chance no longer discounts the cost of being late.
  expect(p.cost).toBeCloseTo(solve({ ...past, chance: 1 }, MONDAY).cost);
  const r = p.rows.find((o) => o.name.startsWith("Electronic"))!;
  const s = past.systems.find((y) => y.name === r.name)!;
  expect(decision(r, true)).toBe("No longer at risk");
  expect(whyChoice(r, s, past, true)).not.toContain("after the result");
  expect(note(past, p, MONDAY, null)).not.toMatch(/is due|before the result|chance/);
});

it("answers the longest allowed list without a long freeze", () => {
  const systems = Array.from({ length: 14 }, (_, i) => ({ ...x.systems[3 + (i % 6)], after: [], name: "S" + i, gated: true }));
  const start = performance.now();
  const p = solve({ ...x, dates: { ...x.dates, readout: addWeeks(MONDAY, 29) }, systems }, MONDAY);
  expect(p.complete).toBe(false);
  expect(performance.now() - start).toBeLessThan(2500);
  const again = performance.now();
  solve({ ...x, dates: { ...x.dates, readout: addWeeks(MONDAY, 29) }, systems }, MONDAY);
  expect(performance.now() - again).toBeLessThan(50);
});
