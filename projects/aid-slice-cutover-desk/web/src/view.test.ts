import { describe, expect, it } from "vitest";
import type { SliceState } from "./types";
import { currentStep, next, verdict } from "./view";

function state(over: Partial<SliceState>, kinds: string[] = []): SliceState {
  return {
    owner: "old",
    epoch: 1,
    arithmetic: "exact",
    gate: { direction: "to-new", open: false, checks: [{ id: "answers", label: "", pass: false, detail: "" }] },
    evidence: { traffic: "full-term", compared: 48, matched: 42, differences: [], kinds: [], acceptedUnder: "" },
    relay: { up: true, waiting: 0, parked: 0 },
    payment: { wouldPay: 0, shouldPay: 0, wrongBy: 0, wrongRows: 0 },
    rows: [],
    journal: kinds.map((kind, i) => ({ seq: 100 - i, at: "", kind, text: "" })),
    ...over,
  };
}
const open = { direction: "", open: true, checks: [] };
const down = { up: false, waiting: 1, parked: 0 };

describe("guided path", () => {
  it("follows the state through all five steps", () => {
    expect(currentStep(state({}))).toBe(0);
    expect(currentStep(state({ gate: open }))).toBe(1);
    expect(currentStep(state({ owner: "new", epoch: 2, gate: open }, ["switch", "stopped"]))).toBe(2);
    expect(currentStep(state({ owner: "new", epoch: 2, relay: down }, ["stopped", "saved", "switch"]))).toBe(3);
    expect(currentStep(state({ owner: "new", epoch: 2, relay: down }, ["refused", "stopped", "saved", "switch"]))).toBe(4);
    expect(currentStep(state({ owner: "new", epoch: 2, gate: open }, ["delivered", "relay", "refused", "stopped", "saved", "switch"]))).toBe(5);
    expect(currentStep(state({ epoch: 3, gate: open }))).toBe(5);
  });

  it("keeps working when the switch has scrolled out of the journal", () => {
    expect(currentStep(state({ owner: "new", epoch: 2, relay: down }, ["stopped", "saved"]))).toBe(3);
  });
});

describe("next press", () => {
  const arithmetic = { traffic: "full-term", compared: 48, matched: 42, kinds: [], acceptedUnder: "", differences: [{ cause: "arithmetic", title: "", why: "", count: 6, paidMore: 4.15, accepted: false, samples: [] }] };

  it("offers the button of each step", () => {
    expect(next(state({ evidence: arithmetic })).press).toBe("match");
    expect(next(state({ gate: open })).press).toBe("to-new");
    expect(next(state({ owner: "new", epoch: 2, gate: open }, ["switch"])).press).toBe("withdraw");
    expect(next(state({ owner: "new", epoch: 2, relay: down }, ["stopped", "saved", "switch"])).press).toBe("to-old");
    expect(next(state({ owner: "new", epoch: 2, relay: down }, ["refused", "stopped", "saved", "switch"])).press).toBe("restart");
    expect(next(state({ owner: "new", epoch: 2, gate: open }, ["delivered", "stopped", "saved", "switch"])).press).toBe(null);
  });

  it("names a way on when the visitor has left the path", () => {
    expect(next(state({ evidence: arithmetic, relay: down })).press).toBe("restart");
    expect(next(state({ arithmetic: "like-old-program" })).press).toBe("replay");
    const row = (s: "changed-behind" | "does-not-fit") => ({ studentId: "S1", state: s }) as SliceState["rows"][number];
    expect(next(state({ owner: "new", epoch: 2, rows: [row("changed-behind")] }, ["job", "switch"]))).toMatchObject({ press: null, step: null });
    expect(next(state({ owner: "new", epoch: 2, rows: [row("does-not-fit")] }, ["parked", "switch"])).text).toContain("S1");
  });
});

describe("verdict", () => {
  it("asks another question once the new service owns the writes", () => {
    expect(verdict(state({})).stamp).toBe("Not yet");
    expect(verdict(state({ gate: open })).stamp).toBe("Ready to switch");
    expect(verdict(state({ owner: "new" })).stamp).toBe("Way back is closed");
    expect(verdict(state({ owner: "new", gate: open })).stamp).toBe("Way back is open");
  });
});
