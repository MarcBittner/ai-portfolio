import { candidates as customerCandidates } from "../lib/engine/customer";
import { byDecision, entities, run } from "../lib/engine/engine";
import { positionFits, candidates as sportsCandidates } from "../lib/engine/sports";
import { emptyState, REVIEW, type Athlete, type Customer } from "../lib/engine/types";
import { sortedPairs } from "../lib/engine/util";
import { tokenize } from "../lib/engine/tokens";
import { dbFailure, HttpError, Unavailable } from "../lib/errors";
import { read } from "../lib/service";
import { worldFromSeed } from "../lib/seed";

const sports = worldFromSeed("sports");
const customer = worldFromSeed("customer");

describe("candidate pairs", () => {
  it("sorts and de-duplicates", () => {
    expect(sortedPairs([[2, 3], [0, 5], [2, 3], [0, 1]])).toEqual([[0, 1], [0, 5], [2, 3]]);
  });
  it("come out ordered and unique for both data sets", () => {
    for (const c of [sportsCandidates(sports.records as Athlete[]), customerCandidates((customer.records as Customer[]).map(tokenize))]) {
      expect(c.length).toBeGreaterThan(0);
      expect(sortedPairs(c)).toEqual(c);
      expect(c.every(([i, j]) => i < j)).toBe(true);
    }
  });
});

describe("records of an unlisted sport", () => {
  it("do not throw while comparing positions", () => {
    expect(positionFits("curling", "lead", "lead")).toBe(true);
    expect(positionFits("curling", "lead", "skip")).toBe(false);
  });
});

describe("entities endpoint", () => {
  it("lists only multi-record entities while the run summary still counts every entity", () => {
    for (const w of [sports, customer]) {
      const st = emptyState();
      const shown = read.entities(w, st);
      expect(shown.every((e) => e.size > 1)).toBe(true);
      expect(run(w, st).entities).toBe(entities(w, st).length);
      expect(run(w, st).entities).toBeGreaterThan(shown.length);
    }
  });
});

describe("queue view", () => {
  it("shows the stored proposal when there is one and the rule-based one when there is not", () => {
    const p = byDecision(customer, REVIEW)[0];
    const key = `${p.a}|${p.b}`;
    const fresh = read.queue(customer, emptyState()).find((x) => x.a === p.a && x.b === p.b)!;
    expect(fresh.proposal_live).toBe(false);
    expect(fresh.proposal).toEqual(customer.spec.heuristic(p));
    const st = emptyState();
    const stored = { ...customer.spec.heuristic(p), verdict: "unsure", label: "stored" };
    st.proposals.set(key, stored);
    const live = read.queue(customer, st).find((x) => x.a === p.a && x.b === p.b)!;
    expect(live.proposal_live).toBe(true);
    expect(live.proposal).toEqual(stored);
  });
});

describe("database errors", () => {
  it("count a lost connection and an unloaded database as unavailable", () => {
    expect(dbFailure("x", { message: "TypeError: fetch failed", code: "" })).toBeInstanceOf(Unavailable);
    expect(dbFailure("x", { message: "no connection", code: "PGRST001" })).toBeInstanceOf(Unavailable);
  });
  it("keep a permission error or a bug as a plain error", () => {
    const e = dbFailure("rs_state", { message: "permission denied", code: "42501" });
    expect(e).not.toBeInstanceOf(Unavailable);
    expect(e).not.toBeInstanceOf(HttpError);
    expect(e.message).toContain("permission denied");
  });
});
