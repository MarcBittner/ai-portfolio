import { describe, expect, it } from "vitest";
import { check, dryMass, inputs, ispOf, measured, normalCdf, physics, SPLIT_KWH_PER_KG, type Fix, type Vehicle } from "./model";
import { after, allPlans, edges, findPlan, look, outlook, reasons, schedule, testFirst } from "./plan";

const fix = (o: Partial<Fix> & { fix: string }): Fix =>
  ({ lead: "", team: o.fix, build: 1, stand: 0, mass: 0, isp: 0, kwh: 0, leak: 0, power: 0, radiator: 0, water: 0, ...o });

// Round numbers: 4 N at 1.25 g/s is 3200 m/s of exhaust speed; 5 kWh/kg; 245 kg dry, 250 kg of water, 5 kg stuck in the tank.
const plain = (): Vehicle => ({
  runs: [1, 2, 3].map((n) => ({ run: `${n}`, thrust: 4, flow: 1.25, counted: true, note: "" })),
  cells: [1, 2, 3].map((n) => ({ run: `${n}`, watts: 1000, water: 200, counted: true, note: "" })),
  masses: [{ item: "all", kg: 245, basis: "weighed" }],
  fixes: [], tests: [],
  rules: {
    shipDays: 20, bar: 90, closeout: 0, delivery: 0, dvNeed: 2100, gasDays: 60, wetLimit: 500, water: 250, residual: 5,
    mission: 100, leak: 0, leakSd: 0, power: 1000, powerPct: 0, radiator: 130, radiatorPct: 0, thrustCal: 0, cellCal: 0,
  },
});

describe("physics, worked out by hand", () => {
  const point = (v: Vehicle, leak: number) => ({ isp: ispOf(v.runs[0]), dry: 245, kwh: 5, leak, power: 1000, radiator: 130 });
  it("delta-v, gas time, heat and launch mass", () => {
    const v = plain();
    const at = physics(point(v, 0), v.rules, [], []);
    expect(at.dv.value).toBeCloseTo(2185.9, 1); // 3200 x ln(495 / 250)
    expect(at.gas.value).toBeCloseTo(1250 / 24, 6); // 250 kg x 5 kWh over 24 kWh a day
    expect(SPLIT_KWH_PER_KG).toBeCloseTo(4.407, 3);
    expect(at.heat.value).toBeCloseTo(118.5, 1); // 1000 W x (1 - 4.407/5)
    expect(at.wet.value).toBe(495);
  });
  it("a leak of 50 g a day for 100 days leaves 5 kg more dead water", () => {
    const v = plain();
    expect(physics(point(v, 50), v.rules, [], []).dv.value).toBeCloseTo(3200 * Math.log(495 / 255), 6);
  });
  it("more array power makes gas sooner and heat worse", () => {
    const v = plain();
    const [, gas0, heat0] = check(v, []);
    const [, gas1, heat1] = check(v, [fix({ fix: "array", power: 200 })]);
    expect(gas1.margin).toBeGreaterThan(gas0.margin);
    expect(heat0.ok).toBe(true);
    expect(heat1.value).toBeCloseTo(142.2, 0);
    expect(heat1.ok).toBe(false);
  });
});

describe("uncertainty", () => {
  it("more runs shrink scatter and not a wrong meter", () => {
    expect(measured([1, 2, 3], 0).sd).toBeCloseTo(1 / Math.sqrt(3), 9);
    expect(measured([1, 2, 3], 0, 6).sd).toBeCloseTo(1 / 3, 9);
    expect(measured([100, 100, 100], 1.5, 1000).sd).toBeCloseTo(1.5, 9);
  });
  it("mass grows by how it is known", () => {
    const m = dryMass([{ item: "a", kg: 100, basis: "weighed" }, { item: "b", kg: 50, basis: "drawn" }, { item: "c", kg: 25, basis: "guess" }]);
    expect(m.mean).toBeCloseTo(100 + 52 + 28, 9);
    expect(m.sd).toBeCloseTo(Math.sqrt(0.25 + 1 + 2.25), 9);
  });
  it("turns margin over spread into a chance", () => {
    expect(normalCdf(0)).toBeCloseTo(0.5, 6);
    expect(normalCdf(1.2816)).toBeCloseTo(0.9, 4);
    expect(normalCdf(-1.96)).toBeCloseTo(0.025, 4);
    const v = plain();
    v.rules.wetLimit = 496.225; // 1.225 kg of margin over a spread of 245 x 0.5 % = 1.225 kg is one sigma
    expect(check(v, [])[3].chance).toBeCloseTo(0.8413, 3);
  });
  it("counts a promised gain as unproven", () => {
    const v = plain();
    v.rules.delivery = 30;
    expect(check(v, [fix({ fix: "radiator", radiator: 100 })])[2].sd).toBeCloseTo(30, 0);
  });
});

describe("schedule", () => {
  it("shares one stand and one crew, and finds the best order", () => {
    // Two crews. A first: stand 2-7, then B 7-8. B first: 4-5, then A 5-10.
    expect(schedule([fix({ fix: "B", build: 4, stand: 1 }), fix({ fix: "A", build: 2, stand: 5 })], 0).finish).toBe(8);
    // One crew. A first: built on days 2 and 6, stand 2-7 and 7-8. B first: built on 4 and 6, stand 4-5 and 6-11.
    const s = schedule([fix({ fix: "B", team: "x", build: 4, stand: 1 }), fix({ fix: "A", team: "x", build: 2, stand: 5 })], 3);
    expect(s.finish).toBe(11);
    expect(s.slots.map((x) => x.fix)).toEqual(["A", "B"]);
  });
  it("a fix that needs no stand does not wait for it", () => {
    expect(schedule([fix({ fix: "A", build: 1, stand: 9 }), fix({ fix: "B", build: 3 })], 0).finish).toBe(10);
  });
});

// Gas takes 52.1 days against 48. The array fixes that and overheats; the radiator pays for it.
const coupled = (): Vehicle => {
  const v = plain();
  v.rules.gasDays = 48;
  v.fixes = [
    fix({ fix: "array", build: 5, stand: 1, power: 200 }),
    fix({ fix: "radiator", build: 4, stand: 1, radiator: 30 }),
    fix({ fix: "cell", build: 12, stand: 3, kwh: -0.45 }),
  ];
  return v;
};

describe("the plan", () => {
  it("one lead's fix breaks another's margin, and the pair closes", () => {
    const v = coupled();
    expect(look(v, [0]).reqs.filter((r) => !r.ok).map((r) => r.key)).toEqual(["heat"]);
    const found = findPlan(allPlans(v));
    expect(found.kind).toBe("ships");
    expect(found.plan.fixes.map((f) => f.fix)).toEqual(["array", "radiator"]);
    expect(found.plan.finish).toBe(6);
  });
  it("gives the reason for each fix taken or left", () => {
    const v = coupled();
    const why = reasons(v, findPlan(allPlans(v)).plan);
    expect(why[0].breaks.map((r) => r.key)).toEqual(["gas"]);
    expect(why[1].breaks.map((r) => r.key)).toEqual(["heat"]);
    expect(why[2]).toMatchObject({ inPlan: false, breaks: [], days: 9 });
  });
  it("says late when only a late plan closes, and none when no plan does", () => {
    const v = coupled();
    v.rules.shipDays = 5;
    expect(findPlan(allPlans(v)).kind).toBe("late");
    v.rules.dvNeed = 9000;
    expect(findPlan(allPlans(v)).kind).toBe("none");
  });
});

describe("test before you cut metal", () => {
  // Only delta-v is in doubt: exhaust speed is known to 1 percent, all of it from a meter that a calibration sets right.
  const doubt = (): Vehicle => {
    const v = plain();
    v.masses = [{ item: "all", kg: 245, basis: "weighed" }];
    Object.assign(v.rules, { thrustCal: 1, bar: 50, dvNeed: 2186.5 }); // as built just misses the 50 percent bar
    v.fixes = [fix({ fix: "nozzle", build: 10, isp: 20 })];
    v.tests = [{ test: "calibrate", measures: "isp", runs: 0, cal: 0, days: 2 }];
    return v;
  };
  it("a coin flip today is a coin flip for the test", () => {
    const v = doubt();
    const odds = outlook(v, v.tests[0], [], v.fixes);
    expect(odds.small).toBeCloseTo(0.49, 1);
    expect(odds.small + odds.full + odds.neither).toBeCloseTo(1, 9);
  });
  it("pays only when the days it may spare beat the days it takes, and the full plan still fits", () => {
    const v = doubt();
    const run = () => { const plans = allPlans(v); return testFirst(v, plans, plans[1]); };
    const [t] = run();
    expect(t.saves).toBeCloseTo(t.odds.small * 10 - 2, 6);
    v.tests[0].days = 6;
    expect(run()).toEqual([]);
    v.tests[0].days = 2;
    v.rules.shipDays = 11;
    expect(run()).toEqual([]);
  });
  it("more runs cannot help when the doubt is in the meter", () => {
    const v = doubt();
    const t = { test: "", measures: "isp" as const, runs: 50, cal: 1, days: 1 };
    const now = inputs(v);
    expect(after(v, t, now).sd).toBeCloseTo(now.isp.sd, 9);
    expect(outlook(v, t, [], v.fixes).small).toBe(0);
  });
});

it("finds the number at which the plan stops closing", () => {
  const v = plain();
  const e = edges(v, look(v, [])).find((x) => x.input === "kwh")!;
  expect(e.high).toBeCloseTo(SPLIT_KWH_PER_KG / 0.87, 4); // 1000 W x (1 - 4.407/x) = 130 W
  expect(e.highBreaks).toBe("heat");
});
