import { describe, expect, it } from "vitest";
import { readCompare } from "./compare";
import { compareValues, certificateValues, makePlan } from "./plan";
import { sample, sampleCompare } from "./sample";
import { check } from "./tables";
import { decisionNote, percent, verdict } from "./text";

const gate = (d = sample(), id = "CEDAR") => makePlan(d).gates.find((g) => g.gate.id === id)!;
const ready = (g: ReturnType<typeof gate>) => g.judged.tests.filter((t) => t.ready).length;

describe("the guided path in the README", () => {
  it("84% may go while 98%, 98% and 100% may not", () => {
    const d = sample(), plan = makePlan(d);
    expect(check(d)).toEqual([]);
    expect(plan.gates.map((g) => [g.gate.id, percent(g.judged.reported), ready(g), g.judged.tests.length, verdict(g)])).toEqual([
      ["FLINT", "84%", 4, 4, "Go"],
      ["CEDAR", "98%", 4, 10, "Go, once the work is done"],
      ["JUNIPER", "98%", 1, 4, "Split the test"],
      ["SALT", "100%", 1, 4, "Go, once the work is done"],
    ]);
    expect(plan.people[0]).toMatchObject({ at: "CEDAR" });
  });

  it("adds up by hand", () => {
    // Room 2B: 25 switchgear points and 40 meter points, 2 controllers: 65 x 0.75 + 2 x 2.
    expect(gate().hours).toEqual({ PLC: 52.75 });
    // 1 failed, 2 at zero, 48 signed alone: 51 x 0.75 + 8 x 2 + 4.
    expect(gate(sample(), "JUNIPER").hours).toEqual({ LIQUID: 58.25 });
    // Split: 22000 + 12 blocked hours x 1300 + 1 day x 30000. Travel 1800.
    expect(makePlan(sample()).total).toBe(22000 + 12 * 1300 + 30000 + 1800);
    expect(makePlan(sample()).total).toBe(69400);
    // Crew return, idle crew hours and late days for the three gates that cannot run in full.
    expect(makePlan(sample()).asReported).toBe(38000 + 14 * 2400 + 4 * 45000 + 22000 + 12 * 1300 + 5 * 30000 + 16000 + 7 * 1100 + 4 * 20000);
    expect([...gate().judged.findings.values()].filter((f) => f.some((x) => x.kind === "changed"))).toHaveLength(64);
    expect(compareValues(sample())).toEqual([{ gate: "CEDAR", change: "CR-118", saves: 67600 }]);
    expect(certificateValues(sample())[0]).toMatchObject({ person: "Priya", lane: "LIQUID", saves: 67600 });
  });

  it("the compare shows more than the record named, frees a person and keeps every date", () => {
    const d = sample(), change = d.changes.find((c) => c.id === "CR-118")!;
    const r = readCompare(d, change, sampleCompare);
    expect(r).toMatchObject({ ok: true, unnamed: ["ATS-2B.POS", "UPS-2B.KW", "UPS-2B.BATT"] });
    Object.assign(change, { compare: true, touched: r.touched });
    const plan = makePlan(d);
    // 6 open points in tests: 5 touched and 1 never checked, on 2 controllers.
    expect(gate(d).hours).toEqual({ PLC: 6 * 0.75 + 4 });
    expect(plan.total).toBe(1800);
    expect(plan.gates.every((g) => g.lateDays === 0 && g.testDate === g.gate.date)).toBe(true);
    expect(plan.people[0]).toMatchObject({ at: "JUNIPER" });
    const note = decisionNote(d, plan, compareValues(d));
    expect(note).toContain("Flint Creek, hall 3 air side (L4, Wed, Jan 13): GO");
    expect(note).toContain("Manager: goes to Juniper Flats, liquid cooling loop 1, 12 h LIQUID");
  });
});
