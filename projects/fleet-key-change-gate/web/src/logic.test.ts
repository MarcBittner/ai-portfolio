import { describe, expect, it } from "vitest";
import { canAct, duration, hint, look, phaseText, possible, spotOf } from "./logic";
import type { Fleet, Phase, Run, Sensor } from "./types";

const sensor = (over: Partial<Sensor>): Sensor => ({
  name: "a", customer: "c", sending: true, touched: true, says: "sending", gateway_says: "accepted", spool_percent: 0, delay_ms: 0,
  keys: [], uses_new: false, received: 0, late: 0, lost: 0, missing: 0, check_in_ms: 6000, can_wake: false, manual: false, ...over,
});
const fleet = (phase: Phase, over: Partial<Fleet> = {}): Fleet =>
  ({ phase, fresh: true, lock: null, run: null, last: {}, refusal: null, sensors: [], strip: { sending: 60, total: 60, delay_ms: 0, gaps_open: 0 }, ...over }) as Fleet;
const run = (over: Partial<Run>): Run => ({ kind: "as written", settled: false, first_alert_ms: null, first_reject_ms: 30, gateway_was_stopped: false, ...over }) as Run;

describe("the buttons", () => {
  it("offer nothing while the fleet is reset", () => expect(possible(fleet("resetting")).size).toBe(0));
  it("offer both ways only from the first keys", () => {
    expect(possible(fleet("healthy")).has("add")).toBe(true);
    expect(possible(fleet("healthy", { fresh: false })).has("add")).toBe(false);
  });
  it("are not greyed out without a word after a run", () => {
    expect(phaseText(fleet("healthy"))).toBe("Healthy.");
    expect(phaseText(fleet("healthy", { fresh: false }))).toContain("Reset the fleet");
  });
  it("leave the fleet to the visitor who has it", () => {
    const taken = fleet("cut off", { lock: { holder: "Visitor 3", left_ms: 1 } });
    expect(canAct(taken, "Visitor 3")).toBe(true);
    expect(canAct(taken, "Visitor 4")).toBe(false);
    expect(canAct(null, "Visitor 4")).toBe(false);
  });
});

describe("the tour", () => {
  it("shows a result only when there is one", () => {
    expect(spotOf(2, fleet("healthy"))).toBeNull();
    expect(spotOf(2, fleet("cut off"))).toBe("says");
    expect(spotOf(3, fleet("recovering", { run: run({}) }))).toBeNull();
    expect(spotOf(3, fleet("healthy", { run: run({ settled: true }) }))).toBe("ledger");
    expect(spotOf(4, fleet("two keys", { refusal: { sentence: "", sensors: [] } }))).toBe("refusal");
  });
  it("waits for the alert and not for a time", () => {
    expect(hint(2, fleet("healthy")).action).toBe("apply-unsafe");
    expect(hint(2, fleet("cut off", { run: run({}) })).done).toBeUndefined();
    expect(hint(2, fleet("cut off", { run: run({ first_alert_ms: 9000 }) })).done).toBe(true);
  });
  it("offers the outage once in the recovery", () => {
    expect(hint(3, fleet("recovering", { run: run({}) })).action).toBe("stop");
    expect(hint(3, fleet("recovering", { run: run({ gateway_was_stopped: true }) })).action).toBeUndefined();
  });
  it("goes from reset to add, to a refusal, to the sensors in the way, to the removal", () => {
    expect(hint(4, fleet("healthy", { fresh: false })).action).toBe("reset");
    expect(hint(4, fleet("healthy")).action).toBe("add");
    const two = [sensor({ name: "x" }), sensor({ name: "y" })];
    expect(hint(4, fleet("two keys", { sensors: [...two, sensor({ name: "z" })] })).action).toBeUndefined();
    expect(hint(4, fleet("two keys", { sensors: two })).action).toBe("remove");
    const justMoved = sensor({ uses_new: true, keys: [{ id: "A", new: false, last_used_ago_ms: 5000 }, { id: "B", new: true, last_used_ago_ms: 0 }] });
    expect(hint(4, fleet("two keys", { sensors: [...two, justMoved] })).action).toBeUndefined();
    const early = sensor({ name: "ferry", uses_new: true, can_wake: true, check_in_ms: 250_000, keys: [{ id: "A", new: false, last_used_ago_ms: 9000 }] });
    expect(hint(4, fleet("two keys", { sensors: [early], refusal: { sentence: "", sensors: [] } })).text).toContain("ferry");
    const refusal = { sentence: "", sensors: [] };
    expect(hint(4, fleet("two keys", { sensors: two, refusal })).text).toContain("x and y");
    expect(hint(4, fleet("two keys", { sensors: [two[0], justMoved], refusal })).text).toContain("in the way: x.");
    expect(hint(4, fleet("two keys", { sensors: two.map((s) => ({ ...s, uses_new: true })), refusal })).action).toBe("remove");
  });
});

it("shows a refused sensor as refused, whatever it says about itself", () => {
  expect(look(sensor({ gateway_says: "refused: unknown_key", says: "asleep" }))).toBe("refused");
  expect(look(sensor({ says: "asleep" }))).toBe("asleep");
  expect(look(sensor({ sending: false }))).toBe("quiet");
});

it("writes durations a person reads", () => {
  expect([null, 34, 10552, 125_000, 239_900].map(duration)).toEqual(["none", "34 ms", "10.6 s", "2 min 5 s", "3 min 59 s"]);
});
