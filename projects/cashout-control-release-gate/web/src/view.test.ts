import { describe, expect, it } from "vitest";
import { bridgeBars, fromTyped, newRule, otherApprover, payload, toTyped, track, typed } from "./view";

const signals = { amount: { label: "", kind: "number" as const }, vpn: { label: "", kind: "flag" as const } };

describe("bridge", () => {
  it("hangs each deduction from the end of the one before", () => {
    const bars = bridgeBars([
      { key: "claimed", label: "", amount: 100 }, { key: "open", label: "", amount: -50 },
      { key: "real", label: "", amount: -20 }, { key: "saved", label: "", amount: 30 }]);
    expect(bars.map((b) => [b.from, b.to])).toEqual([[0, 1], [0.5, 1], [0.3, 0.5], [0, 0.3]]);
  });
  it("draws nothing broken when the rule hits nothing", () => {
    expect(bridgeBars([{ key: "claimed", label: "", amount: 0 }, { key: "saved", label: "", amount: 0 }]).every((b) => b.from === 0 && b.to === 0)).toBe(true);
  });
});

it("keeps the range, the limit and zero on the track", () => {
  const t = track({ key: "people", label: "", value: 27, low: 21, high: 33, limit: 1, status: "fail" });
  for (const x of Object.values(t)) { expect(x).toBeGreaterThan(0); expect(x).toBeLessThan(1); }
  expect(t.limit).toBeLessThan(t.low);
});

it("sends an empty or odd number as typed so the server can name the problem", () => {
  expect([typed("number", ""), typed("number", "1e"), typed("number", "2.5"), typed("text", "7")]).toEqual(["", "1e", 2.5, "7"]);
  const sent = payload({ kind: "set", rule: { id: "R6", name: "x", action: "block", conditions: [{ signal: "amount", op: ">=", value: "20" }, { signal: "vpn", op: "is", value: true }] } }, signals);
  expect(sent.kind === "set" && sent.rule.conditions.map((c) => c.value)).toEqual([20, true]);
});

it("shows shares as percent and sends them as shares", () => {
  const a = { user_value: 22, give_up: 0.07, check_pass: 0.08, check_cost: 0.35, window_days: 30, lockout_cap: 1, loss_cap: 150, min_groups: 8 };
  expect(toTyped(a).give_up).toBe("7");
  expect(fromTyped(toTyped(a)).give_up).toBeCloseTo(0.07);
});

it("never reuses the id of a waiting or live rule", () => {
  expect(newRule([{ id: "R6", name: "", action: "block", conditions: [] }]).id).toBe("R7");
});

it("offers an approver who is not the author", () => {
  expect(otherApprover("Head", ["Head", "Payments lead"])).toBe("Payments lead");
  expect(otherApprover("Fraud analyst", ["Head", "Payments lead"])).toBe("Head");
});
