import { describe, expect, it } from "vitest";
import { countOf } from "../src/control/collector.ts";
import { whyNot, type KeyRow } from "../src/control/rollout.ts";
import { noAnswers, type KeyAnalysis } from "../src/evidence.ts";

const row = (x: Partial<KeyRow> = {}): KeyRow => ({ id: "o.k", name: "k", state: "watching", epoch: 2, grants: [], revokedAt: null, answers: noAnswers(), watchFrom: 1, watchedMs: 30_000, callsWatched: 9, wouldRefuse: 0, liveLast: 1, liveCalls: 9, ...x });
const analysis = (x: Partial<KeyAnalysis> = {}) => ({ advice: "narrow", questions: [], proposal: [], offers: [], ...x }) as unknown as KeyAnalysis;
const full = (g: string) => countOf(g, { gateway: g, boot: "b", handled: 9, received: 9, lost: 0, quietMs: 100 }, { boot: "b", handled: 9 });
const counts = [full("A"), full("B")];
const question = { id: "usage.read a/b", why: "", pairs: [["usage.read", "a/b"]] as [string, string][], missed: true };

describe("6. what stops the switch", () => {
  it("nothing, when all is well", () => expect(whyNot({ analysis: analysis(), row: row(), counts })).toEqual([]));
  it("a gateway whose calls we have not seen", () =>
    expect(whyNot({ analysis: analysis(), row: row(), counts: [full("A"), countOf("B", { gateway: "B", boot: "b", handled: 9, received: 5, lost: 0, quietMs: 100 }, { boot: "b", handled: 12 })] })).toEqual(["Gateway B handled 7 calls we have not seen."]));
  it("too little watching", () => expect(whyNot({ analysis: analysis(), row: row({ watchedMs: 5000, callsWatched: 2 }), counts })).toHaveLength(2));
  it("a call the new token would refuse", () => expect(whyNot({ analysis: analysis(), row: row({ wouldRefuse: 1 }), counts })[0]).toMatch(/would have refused 1/));
  it("an open question, until the owner answers; then a rare job need not run", () => {
    const a = analysis({ advice: "ask", questions: [question] });
    expect(whyNot({ analysis: a, row: row({ callsWatched: 0 }), counts })[0]).toMatch(/1 question is open/);
    expect(whyNot({ analysis: a, row: row({ callsWatched: 0, answers: { ...noAnswers(), keep: [question.id] } }), counts })).toEqual([]);
  });
  it("a key with two programs, a key nobody uses, a key nobody watched, a revoked key", () => {
    expect(whyNot({ analysis: analysis({ advice: "split" }), row: row(), counts })[0]).toMatch(/own key/);
    expect(whyNot({ analysis: analysis({ advice: "revoke" }), row: row(), counts })[0]).toMatch(/Revoke/);
    expect(whyNot({ analysis: analysis(), row: row({ state: "everything" }), counts })[0]).toMatch(/Watch live/);
    expect(whyNot({ analysis: analysis(), row: row({ revokedAt: 1 }), counts })[0]).toMatch(/revoked/);
  });
});
