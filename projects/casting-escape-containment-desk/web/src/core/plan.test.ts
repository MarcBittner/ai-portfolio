import { describe, expect, it } from "vitest";
import { logCheck, recordResults, release, reportDefect } from "./actions";
import { analyze, count } from "./engine";
import { makePlan } from "./plan";
import type { Blade, Dataset, Order, Settings } from "./types";

const S: Settings = {
  mode: "shrink", oneIn: 4, wrongCallPct: 10, station: "CT", hours: 6, hoursPerBlade: 0.5, removed: [],
};
const order = (id: string, part: string, qty: number, late_cost: number): Order =>
  ({ id, customer: "A", part, qty, late_cost, released: false });

/** One bad shipped blade; 24 unproven blades of part P in its shell lot, all in house. */
function lot(orders: Order[]): Dataset {
  const base = { heat: "H1", furnace: "F1", run: 1, hip: "L1", heat_treat: "T1", customer: "", reported: false };
  const blades: Blade[] = [{ ...base, serial: "BAD", part: "P", shell: "S1", location: "shipped", customer: "A", reported: true }];
  for (let i = 1; i <= 24; i++) {
    blades.push({ ...base, serial: `P${String(i).padStart(2, "0")}`, part: "P", shell: "S1", location: "in_house" });
  }
  return {
    blades, orders,
    inspections: blades.map((b) => ({ serial: b.serial, station: "XR", at: "2026-01-05 10:00", after: "heat_treat", result: "accept" })),
    checks: ["CT", "XR"].map((station) => ({ station, at: "2026-01-01 08:00", result: "pass" })),
    capability: [
      { station: "CT", mode: "shrink", hits: 29, trials: 29 },
      { station: "XR", mode: "shrink", hits: 29, trials: 29 },
    ],
    causes: [{ mode: "shrink", step: "shell" }],
  };
}

describe("where the inspection hours go", () => {
  it("spends ten blades to rule the lot out instead of twelve to clear blades one at a time", () => {
    // 6 h at 0.5 h = 12 blades. One at a time that ships the 12-piece order only. Ten clean blades free all 24.
    const p = makePlan(lot([order("O1", "P", 12, 100), order("O2", "P", 12, 80)]), S, 6);
    expect(p.blades).toHaveLength(10);
    expect(p.orders).toEqual(["O1", "O2"]);
    expect(p.oneByOne.orders).toEqual(["O1"]);
    expect(p.lateCost).toBe(0);
  });

  it("falls back to single blades when there are too few hours to rule anything out", () => {
    // 4 h = 8 blades, two short of the ten needed.
    const p = makePlan(lot([order("O1", "P", 6, 50), order("O2", "P", 8, 90)]), S, 4);
    expect(p.orders).toEqual(["O2"]);
    expect(p.blades).toHaveLength(8);
    expect(p.lateCost).toBe(50);
  });

  it("weighs cost, not size: two small orders beat one large one", () => {
    const p = makePlan(lot([order("big", "P", 8, 100), order("s1", "P", 4, 60), order("s2", "P", 4, 60)]), S, 4);
    expect(p.orders).toEqual(["s1", "s2"]);
  });

  it("never sends more than the hours allow and refuses a station that has not proven itself", () => {
    const d = lot([order("O1", "P", 12, 100)]);
    expect(makePlan(d, S, 0).blades).toEqual([]);
    expect(makePlan(d, { ...S, station: "XR" }, 6).refused).toContain("90%");
    const failed = logCheck(d, "CT", "fail");
    expect(makePlan(failed, S, 6).refused).toContain("failed its last check");
    expect(makePlan({ ...d, capability: [] }, { ...S, station: "" }, 6).refused).toBe("No station has a detection study for this defect.");
  });

  it("plans the largest upload without freezing the page", () => {
    const steps = ["heat", "shell", "furnace", "hip", "heat_treat"] as const;
    const blades = Array.from({ length: 2000 }, (_, i): Blade => ({
      serial: `B${i}`, part: `P${i % 4}`, heat: `H${i % 3}`, shell: `S${i % 2}`, furnace: "F1", run: Math.floor(i / 8),
      hip: `L${i % 3}`, heat_treat: "T", location: i % 5 ? "in_house" : "shipped", customer: "A", reported: i === 1000,
    }));
    const d: Dataset = {
      ...lot(Array.from({ length: 12 }, (_, i) => order(`O${i}`, `P${i % 4}`, 100 + i * 7, 1000 + i * 13))),
      blades,
      inspections: blades.flatMap((b) => Array.from({ length: 5 }, () => (
        { serial: b.serial, station: "XR", at: "2026-01-05 10:00", after: "heat_treat" as const, result: "accept" as const }))),
      causes: steps.map((step) => ({ mode: "shrink", step })),
    };
    const start = performance.now();
    makePlan(d, { ...S, oneIn: 100, hoursPerBlade: 0.25 }, 500);
    expect(performance.now() - start).toBeLessThan(3000);
  }, 30000);
});

describe("failure and recovery", () => {
  const orders = [order("O1", "P", 12, 100)];

  it("goes from blocked to released, and turns released blades into customer notices when the station fails", () => {
    let d = lot(orders);
    expect(() => release(d, S, "O1")).toThrow("needs 12, and 0 are free");
    d = recordResults(d, S, makePlan(d, S, 6).blades, "CT", "accept");
    expect(count(analyze(d, S), "free")).toBe(24);
    d = release(d, S, "O1");
    expect(count(analyze(d, S), "free")).toBe(12);
    expect(() => release(d, S, "O1")).toThrow("already released");

    d = logCheck(d, "CT", "fail");
    const a = analyze(d, S);
    expect([count(a, "free"), count(a, "hold"), count(a, "notify")]).toEqual([0, 12, 12]);

    expect(() => recordResults(d, S, ["P24"], "CT", "accept")).toThrow("failed its last check");
    d = logCheck(d, "CT", "pass");
    // Passing again does not bring the voided accepts back: the blades have to be inspected again.
    expect(count(analyze(d, S), "free")).toBe(0);
    d = recordResults(d, S, makePlan(d, S, 6).blades, "CT", "accept");
    expect(count(analyze(d, S), "notify")).toBe(0);
  });

  it("a reject on a planned blade keeps the lot open, whatever the others show", () => {
    const d0 = lot(orders);
    const [first, ...rest] = makePlan(d0, S, 6).blades;
    let d = recordResults(d0, S, rest, "CT", "accept");
    d = recordResults(d, S, [first], "CT", "reject");
    const a = analyze(d, S);
    expect(a.causes[0]).toMatchObject({ cleared: false, needed: null });
    expect(count(a, "free")).toBe(9);
    expect(a.stations.find((s) => s.station === "XR")!.misses).toEqual(["BAD", first]);
  });

  it("refuses results that cannot be true", () => {
    const d = lot(orders);
    expect(() => recordResults(d, S, ["BAD"], "CT", "accept")).toThrow();
    expect(() => recordResults(d, S, ["nope"], "CT", "accept")).toThrow("nope");
    expect(() => reportDefect(d, "P01")).toThrow("in house");
  });
});
