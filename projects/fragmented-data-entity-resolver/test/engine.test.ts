import { entities, queue, byDecision } from "../lib/engine/engine";
import { runEval } from "../lib/engine/evaluate";
import { dice, normEmail, normPhone, tokenize } from "../lib/engine/tokens";
import { emptyState, MERGE, REVIEW, type Customer } from "../lib/engine/types";
import { card, CUSTOMER } from "../lib/engine/customer";
import { validate } from "../lib/engine/ai";
import { worldFromSeed } from "../lib/seed";

const w = worldFromSeed("customer");

describe("customer records", () => {
  it("holds the fixed data set with its traps and answer key", () => {
    expect(w.records.length).toBe(134);
    expect([...new Set(w.trapOf.values())]).toEqual(expect.arrayContaining(["household", "twin", "namesake"]));
    expect(w.truth.size).toBe(124);
    expect(worldFromSeed("customer").pairs.size).toBe(w.pairs.size);
  });

  it("normalises email and phone", () => {
    expect(normEmail("J.Smith+help@Gmail.com")).toBe("jsmith@gmail.com");
    expect(normPhone("(503) 555-0142")).toBe(normPhone("+15035550142"));
  });

  it("matches a typo in a name but not a different name", () => {
    const r = w.records[0] as Customer;
    const t = tokenize(r);
    const typo = tokenize({ ...r, last: r.last.slice(0, 2) + r.last[3] + r.last[2] + r.last.slice(4) });
    const other = tokenize({ ...r, last: "Zzyzx" });
    expect(dice(t.last, typo.last)).toBeGreaterThan(0.6);
    expect(dice(t.last, other.last)).toBeLessThan(0.6);
  });

  it("never gives the linker raw fields", () => {
    const blob = JSON.stringify([queue(w, emptyState()), entities(w, emptyState())]).toLowerCase();
    for (const r of w.records as Customer[]) {
      for (const v of [r.email, normPhone(r.phone), r.dob]) if (v) expect(blob).not.toContain(v.toLowerCase());
    }
    for (const t of w.toks.values()) for (const v of Object.values(t.mask)) expect(v.includes("@") && !v.includes("***")).toBe(false);
  });

  it("keeps households and twins apart by rule", () => {
    const merged = byDecision(w, MERGE);
    expect(merged.filter((p) => w.entityOf.get(p.a) !== w.entityOf.get(p.b))).toEqual([]);
  });

  it("scores the same on every run and passes the gate", () => {
    const r1 = runEval(w), r2 = runEval(worldFromSeed("customer"));
    expect(r1).toEqual(r2);
    expect(r1.gate_failures).toEqual([]);
    expect(r1.modes["rules only"].overall.precision).toBe(1);
    expect(r1.modes["rules + proposer + reviewer"].overall.recall).toBeGreaterThan(r1.modes["rules only"].overall.recall);
  });

  it("trips the gate when a floor is raised", () => {
    expect(runEval(w, { modes: { "rules only": { recall: 1.01 } }, proposer_accuracy: 0 }).gate_failures.length).toBe(1);
  });

  it("downgrades a merge that cites evidence the card does not show", () => {
    const p = byDecision(w, REVIEW)[0];
    const bad = validate({ verdict: "merge", fields: [], reason: "x" }, p, CUSTOMER)!;
    expect(bad.proposal.verdict).toBe("unsure");
    expect(bad.note).not.toBe("");
    expect(validate({ verdict: "maybe" }, p, CUSTOMER)).toBeNull();
    expect(validate({ verdict: "no_merge", fields: [], reason: "x" }, p, CUSTOMER)!.note).toBe("");
  });

  it("builds a match card without raw values", () => {
    const p = byDecision(w, REVIEW)[0];
    const c = card(p, w.toks.get(p.a)!, w.toks.get(p.b)!);
    for (const i of [p.a, p.b]) {
      const r = w.raw.get(i) as Customer;
      for (const v of [r.email, r.dob, r.last]) if (v) expect(c).not.toContain(v);
    }
  });

  it("gives every merged entity its source for each field and its rule for each link", () => {
    const multi = entities(w, emptyState()).filter((x) => x.size > 1);
    expect(multi.length).toBeGreaterThan(0);
    for (const x of multi) {
      expect(x.links.length).toBeGreaterThan(0);
      for (const v of Object.values(x.golden)) expect(x.records).toContain(v.from);
      expect(x.id).toMatch(/^ENT-\w+-\d+$/);
    }
  });
});
