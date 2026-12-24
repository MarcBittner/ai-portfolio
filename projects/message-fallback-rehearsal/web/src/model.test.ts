import { expect, it } from "vitest";
import { FAULTS, handoff, SAFEGUARDS, say, START, type Rehearsal } from "./model";

const run = (go: boolean): Rehearsal => ({
  orders: 400, deadline: 120, options: { ...START.options, same_key: true, fallback_after: 90 }, faults: START.faults, go,
  count: { ok: 389, twice: 5, nothing: 0, late: 0, unreachable: 6 }, calls: 1, fallbacks: 100, cases: {},
  checks: [{ id: "twice", count: 5, share: 1.25, limit: go ? 1.5 : 1, ok: go }],
  causes: [{ outcome: "twice", cause: "x", text: "Why.", fix: null, refs: ["D-1", "D-2"] }, { outcome: "unreachable", cause: "unreachable", text: "No.", fix: null, refs: ["D-8", "D-9"] }],
});

it("the handoff sheet says pass or fail, each switch, and the share of SMS from the run", () => {
  const good = handoff(run(true)), bad = handoff(run(false));
  expect(good).toMatch(/^SIGNED OFF IN REHEARSAL/);
  expect(good).toContain("PASS  Got it twice: 5 (1.25%), limit 1.5%");
  expect(bad).toMatch(/^NOT READY TO GO LIVE/);
  expect(bad).toContain("FAIL  Got it twice: 5 (1.25%), limit 1%");
  expect(good).toContain("25.0% in this rehearsal");
  expect(good).toContain("Ask the shop to check D-8, D-9.");
  expect(good.match(/^ON /gm)).toHaveLength(1);
  expect(good.match(/^OFF /gm)).toHaveLength(SAFEGUARDS.length - 1);
  for (const f of FAULTS) expect(good).toContain(`${f.name}: ${START.faults[f.id]}`);
});

it("trace lines are words, not event names", () => {
  expect(say({ at: 0, who: "you", what: "send", channel: "sms", attempt: 2, key: "D-1/sms/2" })).toBe("Sends the SMS, try 2, key D\u20111/sms/2");
  expect(say({ at: 0, who: "provider", what: "cancel answer", state: "delivered", message: "R-1" })).toBe("Too late to cancel: R\u20111 is delivered");
});
