import { expect, it } from "vitest";
import type { Move } from "./model";
import { sample } from "./sample";
import { liveMoves, liveRules, restore, save } from "./state";

const all: Move[] = [{ kind: "order" }, { kind: "back", change: "425" }, { kind: "hand", repair: "flaky-1", to: "noor" },
  { kind: "pair", area: "Tracking", learner: "caleb", owner: "ines" }, { kind: "stop", change: "412" }, { kind: "hold", promise: "window" }];

it("keeps agreed moves while they still make sense", () => {
  expect(liveMoves(sample(), all)).toEqual(all);
});
it("drops a move once the thing it acts on is gone or settled", () => {
  const p = sample();
  p.changes.find((c) => c.id === "425")!.missing = [];
  p.changes.find((c) => c.id === "412")!.promise = "photo";
  p.repairs = [];
  p.people.find((x) => x.id === "caleb")!.owns.push("Tracking");
  p.promises.find((x) => x.id === "window")!.must = true;
  expect(liveMoves(p, all)).toEqual([{ kind: "order" }]);
});
it("restores what was saved and falls back to the sample on anything else", () => {
  const state = { plan: sample(), applied: all, ruledOut: ["order"], own: true };
  expect(restore(save(state))).toEqual(state);
  for (const bad of [null, "", "{", "{}", '{"plan":{"people":[]}}', save({ ...state, applied: [{ kind: "nonsense" } as unknown as Move] })]) {
    const r = restore(bad);
    expect(r.applied).toEqual([]);
    expect(r.plan.people).toHaveLength(6);
  }
});

it("shows only the ruled out moves that this week still offers", () => {
  const p = sample();
  expect(liveRules(p, ["back:425", "order", "back:425"])).toEqual(["back:425", "order"]);
  p.changes.find((c) => c.id === "425")!.missing = [];
  expect(liveRules(p, ["back:425", "order"])).toEqual(["order"]);
});
