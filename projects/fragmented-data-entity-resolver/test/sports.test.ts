import { byDecision, entities, transfers } from "../lib/engine/engine";
import { runEval } from "../lib/engine/evaluate";
import { compare, normSchool } from "../lib/engine/sports";
import { emptyState, MERGE, NO_MATCH, REVIEW, type Athlete } from "../lib/engine/types";
import { pairKey } from "../lib/engine/pyfmt";
import { worldFromSeed } from "../lib/seed";

const w = worldFromSeed("sports");

describe("college transfers", () => {
  it("scores the same every time and passes the gate with no wrong rule link", () => {
    const r = runEval(w);
    expect(r.gate_failures).toEqual([]);
    expect(r.modes["rules only"].overall.fp).toBe(0);
  });

  it("never merges brothers, a namesake in another sport, or the same name by rule", () => {
    const wrong = byDecision(w, MERGE).filter((p) => !w.truth.has(pairKey(p.a, p.b)));
    expect(wrong).toEqual([]);
    expect([...new Set(w.trapOf.values())]).toEqual(expect.arrayContaining(["brothers", "same name", "other sport"]));
  });

  it("treats an abbreviated school as the same school", () => {
    expect(normSchool("Lakeshore St.")).toBe("Lakeshore State");
  });

  it("sends a position change to a person", () => {
    const moved = [...w.pairs.values()].filter((p) => w.truth.has(pairKey(p.a, p.b)) && p.feats.position === 0);
    expect(moved.length).toBeGreaterThan(0);
    expect(moved.every((p) => p.decision === REVIEW)).toBe(true);
  });

  it("never rejects a true pair outright", () => {
    for (const k of w.truth) {
      expect(w.pairs.has(k)).toBe(true);
      expect(w.pairs.get(k)!.decision).not.toBe(NO_MATCH);
    }
  });

  it("gives a transfer its destination once a person approves the match", () => {
    const before = new Map(transfers(w, emptyState()).map((t) => [t.id, t]));
    const x = byDecision(w, REVIEW).find((p) => w.truth.has(pairKey(p.a, p.b)) && w.toks.get(p.a)!.source === "portal" && w.toks.get(p.b)!.source === "roster" && before.get(p.a)?.state === "review")!;
    const st = emptyState();
    st.decisions.set(pairKey(x.a, x.b), "merge");
    const after = new Map(transfers(w, st).map((t) => [t.id, t])).get(x.a)!;
    expect(after.state).toBe("landed");
    expect(after.to).toEqual([(w.raw.get(x.b) as Athlete).school]);
  });

  it("flags two destinations", () => {
    const st = emptyState();
    for (const p of byDecision(w, REVIEW)) st.decisions.set(pairKey(p.a, p.b), "merge");
    expect(transfers(w, st).some((t) => t.state === "conflict" && t.to.length > 1)).toBe(true);
    expect(entities(w, st).length).toBeLessThan(entities(w, emptyState()).length);
  });

  it("compares the same whichever record comes first", () => {
    const [a, b] = w.records as Athlete[];
    expect(compare(a, b)).toEqual(compare(b, a));
  });
});
