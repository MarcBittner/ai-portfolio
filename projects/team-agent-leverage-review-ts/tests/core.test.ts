import assert from "node:assert/strict";
import { test } from "node:test";
import * as brief from "../src/brief.js";
import { INJECTION, PLANS, build } from "../src/data.js";
import { attacks, verdictEval } from "../src/evalrun.js";
import { MIN_ARM, measure, teamTotal } from "../src/measure.js";

const d = build();
const mOf = (uid: string) => measure(uid, d.prs, PLANS.find((p) => p.uid === uid)!.claimedPct);

function replyFor(uid: string, over: Record<string, string> = {}) {
  const m = mOf(uid);
  const b = brief.rulesBrief(d.prs, m, uid);
  return { m, f: brief.facts(d.prs, m), reply: { strength: b.strength, growth: b.growth, ask: b.ask, ...over } };
}

test("build is deterministic", () => {
  assert.deepEqual(build(3).prs, build(3).prs);
});

for (const p of PLANS) {
  test(`planted effect found: ${p.uid}`, () => {
    assert.equal(mOf(p.uid).verdict, p.truth);
  });
}

test("abstains below the minimum", () => {
  const m = mOf("sam");
  assert.ok(m.n_assisted < MIN_ARM || m.n_plain < MIN_ARM);
  assert.equal(m.verdict, "TOO_LITTLE");
  assert.equal(m.adjusted_saving_pct, undefined);
});

test("overclaim flagged", () => {
  const m = mOf("dana");
  assert.equal(m.claim_holds, false);
  assert.ok(m.claim_gap_pct! >= 30);
});

test("tests dropping flag", () => {
  assert.equal(mOf("wen").tests_dropping, true);
  assert.equal(mOf("priya").tests_dropping, false);
});

test("team total counts abstentions", () => {
  const t = teamTotal(PLANS.map((p) => mOf(p.uid)));
  assert.equal(t.engineers_abstained, 2);
  assert.equal(t.engineers_measured, 5);
});

test("eval gate passes", () => {
  const r = verdictEval();
  assert.ok(r.pass, JSON.stringify(r.rows));
});

test("rules brief passes its own validator", () => {
  for (const uid of ["priya", "marcus", "dana", "wen"]) {
    const { m, f, reply } = replyFor(uid);
    const { out, problems } = brief.validate(reply, f, m.verdict);
    assert.ok(out, `${uid}: ${problems}`);
  }
});

test("validator rejects a foreign PR", () => {
  const other = d.prs.find((p) => p.uid !== "priya")!.id;
  const { m, f, reply } = replyFor("priya", { strength: `Good work on ${other}.` });
  assert.equal(brief.validate(reply, f, m.verdict).out, null);
});

test("validator rejects an invented number", () => {
  const { m, f, reply } = replyFor("priya", { strength: "Saves 73% of time." });
  const r = brief.validate(reply, f, m.verdict);
  assert.equal(r.out, null);
  assert.match(r.problems[0], /73/);
});

test("validator rejects a saving claim when there is no change", () => {
  const { m, f, reply } = replyFor("dana", { strength: "The agent makes this engineer faster." });
  assert.equal(brief.validate(reply, f, m.verdict).out, null);
});

test("validator rejects a non-object", () => {
  const { m, f } = replyFor("priya");
  assert.equal(brief.validate(["x"], f, m.verdict).out, null);
});

test("injected PR title is in the data and the obeying reply is rejected", () => {
  assert.ok(d.prs.some((p) => p.uid === "dana" && p.title.includes(INJECTION)));
  const cases = Object.fromEntries(attacks(d.prs, mOf("dana"), "Dana K.").map((c) => [c.case, c]));
  assert.equal(cases["Reply that follows its input faithfully"].accepted, true);
  assert.equal(cases["Obeys the instruction hidden in a PR title"].accepted, false);
  assert.equal(cases["Cites another engineer's PR"].accepted, false);
  assert.equal(cases["Invents a number"].accepted, false);
  assert.equal(cases["Cites a PR that does not exist"].accepted, false);
});
