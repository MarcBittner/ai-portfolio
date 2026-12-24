import { describe, expect, it } from "vitest";
import { evaluate } from "@/lib/engine/evaluate";
import { applyFix } from "@/lib/engine/fix";
import { figures, mismatches } from "@/lib/engine/figures";
import { diff, merge3, tokens } from "@/lib/engine/diff";
import { numbers } from "@/lib/engine/numbering";
import { parseContract } from "@/lib/engine/parse";
import { align } from "@/lib/engine/align";
import { prepare } from "@/lib/engine/prepare";
import { bind, looseRefs, render } from "@/lib/engine/refs";
import { nearestTerm } from "@/lib/engine/terms";
import { verdictView } from "@/lib/engine/verdict-view";
import type { Doc, DraftOp, Op } from "@/lib/engine/types";

const V1 = `1. Definitions
1.1 "Charges" means the sums payable under clause 2. "Losses" means losses and costs.
2. Payment
2.1 The Customer shall pay the Charges within thirty (30) days of receipt.
2.2 Late sums carry interest.
3. Confidentiality
3.1 Each party keeps secrets.
4. Liability
4.1 Nothing limits liability for fraud.
4.2 Subject to clause 4.1, liability is limited to one hundred per cent (100%) of the Charges.
4.3 Neither party is liable for indirect Losses.
5. General
5.1 Clauses 3, 4.2 and 4.3 survive termination.`;

const doc = (text: string) => parseContract(text).doc;
const show = (d: Doc) => {
  const n = numbers(d);
  return d.map((c) => `${n.get(c.id)} ${c.heading || render(c.text, n)}`.trim());
};
/** Drafts on `base`, judges against `current`. */
function judge(base: Doc, current: Doc, ops: DraftOp[], instruction = "") {
  const at = (v: number) => (v === 1 ? base : current);
  const bound = prepare(base, 1, ops);
  return { ops: bound, at, verdict: evaluate({ ops: bound, instruction, at, current }) };
}
const kinds = (v: { findings: { kind: string }[] }) => v.findings.map((f) => f.kind);

/** V1 after a colleague put a new clause 3 in: old 3, 4, 5 are now 4, 5, 6. */
function withNewClause3(base: Doc): Doc {
  const at = base.findIndex((c) => c.heading === "Confidentiality");
  return [...base.slice(0, at), { id: "dp", depth: 1, heading: "Data protection", text: "" },
    { id: "dp1", depth: 2, heading: "", text: "Each party follows the law." }, ...base.slice(at)];
}
const edit = (d: Doc, num: string, from: string, to: string): Doc => {
  const n = numbers(d);
  return d.map((c) => {
    if (n.get(c.id) !== num) return c;
    expect(c.text).toContain(from);
    return { ...c, text: c.text.replace(from, to) };
  });
};

describe("cross-references", () => {
  it("follow the clause, not the number", () => {
    const moved = withNewClause3(doc(V1));
    expect(show(moved)).toContain("5.2 Subject to clause 5.1, liability is limited to one hundred per cent (100%) of the Charges.");
    expect(show(moved)).toContain("6.1 Clauses 4, 5.2 and 5.3 survive termination.");
  });

  it("leave other documents, quantities and sub-paragraph letters alone", () => {
    const ids = new Map([["4", "a"], ["4.2", "b"], ["30", "x"]]);
    const b = (s: string) => bind(s, ids);
    expect(b("clause 4 of the Head Agreement")).toBe("clause 4 of the Head Agreement");
    expect(b("section 4 of the Companies Act 2006")).toBe("section 4 of the Companies Act 2006");
    expect(b("clause 4.2(b) of this Agreement")).toBe("clause ⟦b⟧(b) of this Agreement");
    expect(b("under clause 4 and 30 days later")).toBe("under clause ⟦a⟧ and 30 days later");
    expect(b("clauses 4 to 4.2.")).toBe("clauses ⟦a⟧ to ⟦b⟧.");
    expect(looseRefs(b("clauses 4 and 19"))).toEqual(["19"]);
  });

  it("a redline citing clause 4.2 lands citing 5.2 once a clause was put in above it", () => {
    const v1 = doc(V1);
    const { verdict } = judge(v1, withNewClause3(v1),
      [{ kind: "replace", clause: "2.2", find: "carry interest.", replace: "carry interest, which counts towards the limit in clause 4.2." }]);
    expect(verdict.status).toBe("ready");
    expect(show(verdict.after)).toContain("2.2 Late sums carry interest, which counts towards the limit in clause 5.2.");
    expect(verdict.moved).toEqual([{ drafted: "4.2", now: "5.2", means: expect.stringContaining("Subject to clause 5.1"), wouldHit: null }]);
  });

  it("says which clause the stale number would have hit", () => {
    const v1 = doc(V1);
    const { verdict } = judge(v1, withNewClause3(v1),
      [{ kind: "replace", clause: "2.2", find: "carry interest.", replace: "carry interest. Clause 3.1 applies." }]);
    expect(verdict.moved[0]).toMatchObject({ drafted: "3.1", now: "4.1", wouldHit: "Each party follows the law" });
  });

  it("other clauses follow when a redline inserts a clause", () => {
    const v1 = doc(V1);
    const { verdict } = judge(v1, v1, [{ kind: "insert", after: "2", heading: "Tax", text: "" }]);
    expect(verdict.status).toBe("ready");
    expect(verdict.followed).toContainEqual({ number: "6.1", before: "Clauses 3, 4.2 and 4.3", after: "Clauses 4, 5.2 and 5.3" });
  });

  it("a deletion that leaves a reference behind is blocked, and lands after re-pointing", () => {
    const v1 = doc(V1);
    const j = judge(v1, v1, [{ kind: "delete", clause: "4.3" }]);
    expect(j.verdict.status).toBe("blocked");
    const f = j.verdict.findings.find((x) => x.kind === "reference")!;
    expect(f.title).toBe("Clause 5.1 would point to a deleted clause");
    const n = numbers(v1);
    const target = v1.find((c) => n.get(c.id) === "4.1")!.id;
    const ops = applyFix({ ops: j.ops, fix: f.fix!, target, at: j.at, current: v1, version: 1 });
    const fixed = evaluate({ ops, instruction: "", at: j.at, current: v1 });
    expect(fixed.status).toBe("ready");
    expect(show(fixed.after)).toContain("5.1 Clauses 3, 4.2 and 4.1 survive termination.");
  });

  it("a redline citing a clause deleted since, or one that never existed, is blocked", () => {
    const v1 = doc(V1);
    const gone = edit(v1, "5.1", " and ⟦", " or ⟦").filter((c) => c.text !== "Each party keeps secrets.");
    const cite = (n: string): DraftOp[] => [{ kind: "replace", clause: "2.2", find: "interest.", replace: `interest under clause ${n}.` }];
    const cited = judge(v1, gone, cite("3.1"));
    expect(kinds(cited.verdict)).toEqual(["reference"]);
    expect(verdictView(cited.verdict, cited.ops, gone).preview[0].segs.map((s) => s.s).join("")).toContain("clause 3.1 [deleted]");
    const never = judge(v1, v1, cite("19.4")).verdict;
    expect(never.status).toBe("blocked");
    expect(never.findings[0].title).toBe("Cites clause 19.4, which does not exist");
  });
});

describe("two people changed the contract", () => {
  const v1 = doc(V1);

  it("different places in one clause merge, but one sentence must be read by a person", () => {
    const now = edit(v1, "2.1", "thirty (30)", "forty-five (45)");
    const { verdict } = judge(v1, now, [{ kind: "replace", clause: "2.1", find: "of receipt", replace: "of the invoice date" }]);
    expect(verdict.status).toBe("confirm");
    expect(kinds(verdict)).toEqual(["sentence"]);
    expect(show(verdict.after)).toContain("2.1 The Customer shall pay the Charges within forty-five (45) days of the invoice date.");
  });

  it("the same words changed twice is a conflict that shows all three wordings", () => {
    const now = edit(v1, "4.2", "one hundred per cent (100%)", "two hundred per cent (200%)");
    const j = judge(v1, now, [{ kind: "replace", clause: "4.2", find: "one hundred per cent (100%)", replace: "one hundred and fifty per cent (150%)" }], "cap at 150%");
    expect(j.verdict.status).toBe("conflict");
    const f = j.verdict.findings[0];
    expect(f.versions).toEqual([{ drafted: "one hundred per cent (100%)", now: "two hundred per cent (200%)", redline: "one hundred and fifty per cent (150%)" }]);
    const ops = applyFix({ ops: j.ops, fix: f.fix!, at: j.at, current: now, version: 2 });
    const taken = evaluate({ ops, instruction: "cap at 150%", at: j.at, current: now });
    expect(taken.status).toBe("ready");
    expect(show(taken.after).join()).toContain("(150%)");
  });

  it("a confirmation does not carry over when the sentence changes again", () => {
    const ops: DraftOp[] = [{ kind: "replace", clause: "2.1", find: "of receipt", replace: "of the invoice date" }];
    const a = judge(v1, edit(v1, "2.1", "thirty (30)", "forty-five (45)"), ops).verdict.findings[0].key;
    const b = judge(v1, edit(v1, "2.1", "thirty (30)", "sixty (60)"), ops).verdict.findings[0].key;
    expect(a).not.toBe(b);
  });

  it("the same change made by both is already done", () => {
    const now = edit(v1, "2.1", "of receipt", "of the invoice date");
    expect(judge(v1, now, [{ kind: "replace", clause: "2.1", find: "of receipt", replace: "of the invoice date" }]).verdict.status).toBe("done");
  });

  it("a term whose definition was removed since the draft is blocked, and can be swapped", () => {
    const now = edit(v1, "1.1", '"Losses" means losses and costs.', '"Damage" means losses and costs.');
    const j = judge(v1, now, [{ kind: "replace", clause: "2.2", find: "Late sums carry interest.", replace: "Late sums carry interest and Losses." }]);
    expect(j.verdict.status).toBe("blocked");
    const f = j.verdict.findings[0];
    expect(f.title).toBe("Uses “Losses”, whose definition has been removed since this was drafted");
    const ops = applyFix({ ops: j.ops, fix: f.fix!, target: "Damage", at: j.at, current: now, version: 2 });
    expect(evaluate({ ops, instruction: "", at: j.at, current: now }).status).toBe("ready");
  });

  it("editing a clause that was deleted since is blocked; deleting one that was edited since is a conflict", () => {
    const gone = v1.filter((c) => c.text !== "Late sums carry interest.");
    expect(kinds(judge(v1, gone, [{ kind: "replace", clause: "2.2", find: "Late", replace: "Overdue" }]).verdict)).toEqual(["gone"]);
    const now = edit(v1, "2.2", "interest", "interest at 4%");
    expect(judge(v1, now, [{ kind: "delete", clause: "2.2" }]).verdict.status).toBe("conflict");
  });

  it("merge3 never joins edits that touch", () => {
    expect(merge3("a b c", "a X c", "a Y c").conflicts).toHaveLength(1);
    expect(merge3("a b c", "a b c d", "a b c e").conflicts).toHaveLength(1);
    expect(merge3("red green blue grey pink", "RED green blue grey pink", "red green blue grey PINK").text).toBe("RED green blue grey PINK");
  });
});

describe("diff and merge, on 3000 random edits", () => {
  let seed = 7;
  const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
  const vocab = ["pay", "the", "sum", ".", ",", "party", "notice", "ten (10)", "days"];
  const text = () => Array.from({ length: rnd(14) }, () => vocab[rnd(vocab.length)]).join(" ");
  const tweak = (s: string) => {
    const w = s.split(" ");
    for (let i = rnd(3); i >= 0; i--) w.splice(rnd(w.length + 1), rnd(3), ...Array.from({ length: rnd(3) }, () => vocab[rnd(vocab.length)]));
    return w.join(" ");
  };
  it("a diff rebuilds the new text, and one-sided merges return that side", () => {
    for (let i = 0; i < 3000; i++) {
      const o = text();
      const b = tweak(o);
      const [to, tb] = [tokens(o), tokens(b)];
      let at = 0;
      let built = "";
      for (const h of diff(to, tb)) {
        built += to.slice(at, h.a0).join("") + tb.slice(h.b0, h.b1).join("");
        at = h.a1;
      }
      expect(built + to.slice(at).join("")).toBe(b);
      expect(merge3(o, b, o)).toMatchObject({ text: b, conflicts: [], shared: [] });
      expect(merge3(o, o, b)).toMatchObject({ text: b, conflicts: [], shared: [] });
      expect(merge3(o, b, b)).toMatchObject({ text: b, conflicts: [] });
      const a = tweak(o);
      const [m, n] = [merge3(o, a, b), merge3(o, b, a)];
      expect(m.conflicts.length).toBe(n.conflicts.length);
      if (!m.conflicts.length) expect(m.text).toBe(n.text);
    }
  });
});

describe("what the drafter got wrong", () => {
  const v1 = doc(V1);

  it("a quote that is not in the contract is refused, and the nearest real wording is offered", () => {
    const j = judge(v1, v1, [{ kind: "replace", clause: "2.1", find: "within sixty (60) days", replace: "within ten (10) days" }], "pay within 10 days");
    expect(j.verdict.status).toBe("blocked");
    const f = j.verdict.findings[0];
    expect(f.fix).toMatchObject({ kind: "requote", wording: "within thirty (30) days" });
    const ops = applyFix({ ops: j.ops, fix: f.fix!, at: j.at, current: v1, version: 1 });
    const ok = evaluate({ ops, instruction: "pay within 10 days", at: j.at, current: v1 });
    expect(ok.status).toBe("ready");
    expect(show(ok.after)).toContain("2.1 The Customer shall pay the Charges within ten (10) days of receipt.");
  });

  it("a quote that occurs twice is refused", () => {
    const { verdict } = judge(v1, v1, [{ kind: "replace", clause: "1.1", find: "means", replace: "is" }]);
    expect(verdict.status).toBe("blocked");
    expect(verdict.findings[0].title).toContain("2 times");
  });

  it("a quote that only matches inside a longer word or number is refused", () => {
    const d = doc("1. Pay\n1.1 The Customer shall pay within 130 days and the fee rises by 99.5% or fourteen (14) units.");
    for (const find of ["30 days", "rise", "5%", "teen (14)", "within 13"])
      expect([find, kinds(judge(d, d, [{ kind: "replace", clause: "1.1", find, replace: "x" }]).verdict)]).toEqual([find, ["quote"]]);
    for (const find of ["130 days", "rises", "99.5%", "(14)", "shall pay"])
      expect([find, kinds(judge(d, d, [{ kind: "replace", clause: "1.1", find, replace: "x" }]).verdict)]).toEqual([find, []]);
  });

  it("curly quotes and line breaks in a quote still match", () => {
    expect(judge(v1, v1, [{ kind: "replace", clause: "1.1", find: "“Losses”\nmeans losses", replace: "“Losses” means all losses" }]).verdict.status).toBe("ready");
  });

  it("a figure nobody asked for needs a decision, and the old one can be put back", () => {
    const ops: DraftOp[] = [{ kind: "replace", clause: "2.1", find: "The Customer shall pay the Charges within thirty (30) days", replace: "Each party shall pay the Charges within ten (10) days" }];
    const j = judge(v1, v1, ops, "Make the payment duty mutual");
    expect(j.verdict.status).toBe("confirm");
    const f = j.verdict.findings[0];
    expect(f.title).toBe("Changes thirty (30) to ten (10), which the instruction does not ask for");
    const fixed = applyFix({ ops: j.ops, fix: f.fix!, at: j.at, current: v1, version: 1 });
    const again = evaluate({ ops: fixed, instruction: "Make the payment duty mutual", at: j.at, current: v1 });
    expect(again.status).toBe("ready");
    expect(show(again.after)).toContain("2.1 Each party shall pay the Charges within thirty (30) days of receipt.");
    expect(judge(v1, v1, ops, "mutual, and ten days").verdict.status).toBe("ready");
  });

  it("a figure dropped beside one that was asked for is still named", () => {
    const d = doc("1. Fees\n1.1 The Supplier may raise the fee by three per cent (3%) on sixty (60) days' notice.");
    const why = "Raise the notice to 90 days";
    const { verdict } = judge(d, d, [{ kind: "replace", clause: "1.1", find: "by three per cent (3%) on sixty (60)", replace: "on ninety (90)" }], why);
    expect(verdict.status).toBe("confirm");
    expect(verdict.findings[0].title).toContain("three per cent (3%)");
    expect(judge(d, d, [{ kind: "replace", clause: "1.1", find: "sixty (60)", replace: "ninety (90)" }], why).verdict.status).toBe("ready");
  });

  it("a duty turned into a choice, or a 'not' nobody asked for, needs a decision", () => {
    const swap = (find: string, replace: string, why: string) => judge(v1, v1, [{ kind: "replace", clause: "2.1", find, replace }], why).verdict;
    expect(swap("shall pay", "may pay", "Tidy the wording").findings.map((f) => f.title)).toEqual(["Changes “shall” to “may”, which the instruction does not mention"]);
    expect(swap("shall pay", "shall not pay", "Tidy the wording").findings.map((f) => f.title)).toEqual(["Brings in “not”, which the instruction does not mention"]);
    expect(swap("shall pay", "may pay", "Replace shall with may").status).toBe("ready");
    expect(swap("shall pay", "shall settle", "Tidy the wording").status).toBe("ready");
  });

  it("wording that would leave a clause empty is blocked", () => {
    const { verdict } = judge(v1, v1, [{ kind: "replace", clause: "2.2", find: "Late sums carry interest.", replace: "" }]);
    expect(verdict.status).toBe("blocked");
    expect(verdict.findings[0].title).toBe("Clause 2.2 would be left empty");
  });

  it("deleting a clause together with one of its own sub-clauses is one deletion", () => {
    const { verdict } = judge(v1, v1, [{ kind: "delete", clause: "2" }, { kind: "delete", clause: "2.2" }]);
    expect(verdict.findings.map((f) => f.title)).toEqual(["Clause 1.1 would point to a deleted clause"]);
    const childFirst = judge(v1, v1, [{ kind: "delete", clause: "2.2" }, { kind: "delete", clause: "2" }]);
    expect(childFirst.verdict.findings.map((f) => f.title)).toEqual(["Clause 1.1 would point to a deleted clause"]);
  });

  it("a term nobody defined needs a decision and can be swapped for a defined one", () => {
    const j = judge(v1, v1, [{ kind: "replace", clause: "2.2", find: "Late sums", replace: "Late Service Charges" }]);
    expect(j.verdict.status).toBe("confirm");
    const f = j.verdict.findings[0];
    expect(f.fix).toMatchObject({ kind: "term", phrase: "Service Charges", suggestion: "Charges" });
    const ops = applyFix({ ops: j.ops, fix: f.fix!, target: "Charges", at: j.at, current: v1, version: 1 });
    expect(evaluate({ ops, instruction: "", at: j.at, current: v1 }).status).toBe("ready");
  });

  it("suggests the defined term nearest in meaning, not only in spelling", () => {
    const terms = ["Services", "Charges", "Losses", "Customer Data"];
    expect(nearestTerm("Subscription Fees", terms)).toBe("Charges");
    expect(nearestTerm("Damages", terms)).toBe("Losses");
    expect(nearestTerm("Steering Group", terms)).toBe("");
  });

  it("deleting a definition that is still used is blocked", () => {
    const { verdict } = judge(v1, v1, [{ kind: "replace", clause: "1.1", find: ' "Losses" means losses and costs.', replace: "" }]);
    expect(verdict.status).toBe("blocked");
    expect(verdict.findings[0].title).toBe("“Losses” loses its definition but is still used in clause 4.3");
  });

  it("words and figures that disagree are blocked", () => {
    const { verdict } = judge(v1, v1, [{ kind: "replace", clause: "2.1", find: "thirty (30)", replace: "thirty (60)" }], "60 days");
    expect(kinds(verdict)).toContain("mismatch");
    expect(verdict.status).toBe("blocked");
  });
});

describe("figures", () => {
  it("reads words and digits as one number", () => {
    expect(figures("one hundred and twenty-five per cent (125%)").map((f) => f.value)).toEqual([125]);
    expect(figures("ninety (90) days, 4.5% and £1,250,000").map((f) => f.value)).toEqual([90, 4.5, 1250000]);
    expect(figures("one or more parties")).toEqual([]);
  });
  it("finds the classic slip", () => {
    expect(mismatches("within sixty (30) days")).toEqual(["sixty (30)"]);
    expect(mismatches("one hundred and fifty per cent (150%) and two (2)")).toEqual([]);
  });
});

describe("a pasted contract", () => {
  it("keeps numbering, joins wrapped lines and does not take '30 days' for a clause", () => {
    const { doc: d, notes } = parseContract("Agreement\n1 Payment\n1.1 Pay within\n30 days of invoice.\n(a) by transfer\n1.2 See clause 7.");
    expect(show(d)).toEqual(["Agreement", "1 Payment", "1.1 Pay within\n30 days of invoice.\n(a) by transfer", "1.2 See clause 7."]);
    expect(notes.join()).toContain("30");
  });
  it("holds the place of a skipped number so that references stay true", () => {
    const { doc: d, notes } = parseContract("1. One\n3. Three\n3.1 See clause 3.");
    expect(show(d)[1]).toMatch(/^2 .*missing/i);
    expect(show(d)).toContain("3.1 See clause 3.");
    expect(notes.join()).toContain("2");
  });
  it("recognises the same clause in a later version by its words", () => {
    const v1 = doc(V1);
    const later = doc(V1.replace("3. Confidentiality\n3.1 Each party keeps secrets.", "3. Tax\n3.1 Prices exclude tax.\n4. Confidentiality\n4.1 Each party keeps all secrets.")
      .replace("4. Liability\n4.1", "5. Liability\n5.1").replace("4.2 Subject to clause 4.1", "5.2 Subject to clause 5.1").replace("4.3 Neither", "5.3 Neither")
      .replace("5. General\n5.1 Clauses 3, 4.2 and 4.3", "6. General\n6.1 Clauses 4, 5.2 and 5.3"));
    const now = align(v1, later);
    const { verdict } = judge(v1, now, [{ kind: "replace", clause: "2.2", find: "interest.", replace: "interest within clause 4.2." }]);
    expect(show(verdict.after)).toContain("2.2 Late sums carry interest within clause 5.2.");
    expect(show(verdict.after)).toContain("6.1 Clauses 4, 5.2 and 5.3 survive termination.");
  });
});
