import { describe, expect, it } from "vitest";
import type { Call, Decision, Outcome, Reading, Status } from "./types";
import { heardFields, marked, nextCall, nextStep } from "./view";

const call = (status: Status, outcome?: Outcome) =>
  ({ status, decision: outcome ? ({ outcome, total: 87600 } as Decision) : null }) as Call;

describe("next step", () => {
  it("offers a lookup, and never a second write, while the outcome is unknown", () => {
    expect(nextStep(call("unknown", "authorize"))?.path).toBe("recover");
  });
  it("asks for missing facts before it offers to authorize", () => {
    expect(nextStep(call("open"))?.path).toBe("read");
    expect(nextStep(call("open", "ask"))?.path).toBe("ask");
    expect(nextStep(call("open", "authorize"))?.label).toBe("Authorize $876.00");
  });
  it("offers nothing on a closed call", () => {
    expect(nextStep(call("authorized", "authorize"))).toBeNull();
  });
});

describe("next call", () => {
  const calls = (...s: Status[]) => s.map((status, i) => ({ id: `c${i}`, status }) as Call);
  it("goes forward, then back to calls that were skipped", () => {
    expect(nextCall(calls("open", "authorized", "denied", "open"), "c1")?.id).toBe("c3");
    expect(nextCall(calls("unknown", "authorized", "denied"), "c2")?.id).toBe("c0");
  });
  it("is empty when no shop waits", () => {
    expect(nextCall(calls("authorized", "denied"), "c0")).toBeUndefined();
  });
});

describe("what was heard", () => {
  it("shows a rough mileage as missing, with the words the shop used", () => {
    const r = { odometer: null, work_started: false, quotes: { odometer: "Just over 98,000." } } as unknown as Reading;
    const fields = heardFields({ ...r, contract: null, vin8: null, repair_order: null, cause: null, labor_rate: null });
    expect(fields.find((f) => f.label === "Odometer")).toEqual(
      { label: "Odometer", value: null, quote: "Just over 98,000." });
    expect(fields.find((f) => f.label === "Work started")?.value).toBe("No");
  });
  it("marks whole sentences and leaves decimals alone", () => {
    const parts = marked("Water pump, 3.0 hours, $218.00. Our labor rate is $165.00.", ["Our labor rate is $165.00."]);
    expect(parts.map((p) => p.used)).toEqual([false, true]);
  });
});
