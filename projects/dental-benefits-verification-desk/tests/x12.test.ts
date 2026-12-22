import { describe, expect, it } from "vitest";
import { guard, readRestrictionsByRules, toBreakdown, validateRestrictions } from "../src/breakdown.js";
import { send270 } from "../src/clearinghouse.js";
import { scenario } from "../src/scenarios.js";
import { build270, parse271, segments } from "../src/x12.js";

const s = scenario("clean")!;
const request = build270({ trace: "T1", payerId: "P1", payerName: s.payer.name, npi: "1999999999", serviceDate: "2030-01-02", ...s.patient });

describe("270 and 271", () => {
  it("builds an inquiry whose SE count matches its segments", () => {
    const lines = segments(request);
    expect(lines.at(-1)).toBe(`SE*${lines.length}*0001`);
    expect(request).toContain("DTP*291*D8*20300102");
  });

  it("turns patient coinsurance into the share the plan pays", () => {
    expect(toBreakdown(parse271(send270(s, request, 1, 1)))).toEqual({
      active: true, annualMax: 1500, annualRemaining: 1180, deductible: 50, deductibleRemaining: 0,
      preventivePct: 100, basicPct: 80, majorPct: 50, preventivePerYear: 2,
    });
  });

  it("rejects a draft that differs from the segments, and passes the faithful one", () => {
    const parsed = parse271(send270(s, request, 1, 1));
    const draft = toBreakdown(parsed);
    expect(guard(draft, parsed, "preventive")).toEqual([]);
    expect(guard({ ...draft, preventivePct: 0 }, parsed, "preventive").map((p) => p.rule)).toEqual(["grounded-in-271"]);
  });

  it("reads free-text clauses and discards a model quote the payer never wrote", () => {
    const notes = ["MISSING TOOTH CLAUSE APPLIES"];
    expect(readRestrictionsByRules(notes)[0]!.kind).toBe("missing-tooth");
    const out = validateRestrictions(notes, { restrictions: [{ kind: "waiting-period", quote: "12 MONTH WAITING PERIOD" }] });
    expect(out.accepted).toEqual([]);
    expect(out.rejected).toHaveLength(1);
  });
});
