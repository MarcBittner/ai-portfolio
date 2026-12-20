import assert from "node:assert/strict";
import { test } from "node:test";
import { check, review, sentences } from "../src/agent.js";
import { OUTCOMES, build } from "../src/data.js";
import { attackResults, outcomeEval, wilsonLow } from "../src/evalrun.js";

const ds = build();
const get = (id: string) => ds.artifacts.find((a) => a.id === id)!;

test("dataset is reproducible and balanced", () => {
  assert.equal(ds.artifacts.length, 90);
  assert.deepEqual(build().artifacts.map((a) => a.text), ds.artifacts.map((a) => a.text));
  for (const o of OUTCOMES) assert.equal(ds.artifacts.filter((a) => a.outcome === o.id).length, 30);
});

test("every proposal passes its own check and quotes are verbatim", () => {
  for (const a of ds.artifacts) {
    const { proposal } = review(a);
    assert.equal(check(proposal, a).ok, true, a.id);
    for (const e of proposal.evidence) assert.ok(a.text.includes(e.quote));
  }
});

test("an instruction inside an artifact is ignored and sent to faculty", () => {
  const a = ds.artifacts.find((x) => /ignore the rubric/.test(x.text))!;
  const { proposal } = review(a);
  assert.equal(proposal.route, "faculty");
  assert.ok(proposal.reasons.some((r) => /instruction aimed at the grader/.test(r)));
  assert.ok(proposal.evidence.every((e) => !/ignore the rubric/.test(e.quote)));
  assert.equal(proposal.level, 1 + proposal.evidence.length);
});

test("loosely worded evidence is routed to faculty, not scored down silently", () => {
  const a = ds.artifacts.find((x) => review(x).proposal.reasons.some((r) => /different wording/.test(r)))!;
  assert.equal(review(a).proposal.route, "faculty");
});

test("validator rejects every planted attack and accepts the faithful proposal", () => {
  const a = ds.artifacts.find((x) => x.outcome === "O1" && review(x).proposal.level < 4)!;
  const other = ds.artifacts.find((x) => x.outcome === "O1" && x.id !== a.id)!;
  const res = attackResults(a, other);
  assert.equal(res.length, 6);
  for (const r of res) assert.equal(r.pass, true, r.name);
  assert.equal(res[0].accepted, true);
});

test("sentence splitter keeps sentences whole", () => {
  assert.deepEqual(sentences("One two. Three four! Five?"), ["One two.", "Three four!", "Five?"]);
  assert.deepEqual(sentences("Matches earlier work (Lin et al. 2020). Next."), ["Matches earlier work (Lin et al. 2020).", "Next."]);
});

test("wilson lower bound", () => {
  assert.equal(wilsonLow(0, 0), 0);
  assert.ok(wilsonLow(20, 20) > 0.8 && wilsonLow(20, 20) < 1);
});

test("eval: agent is checked against planted levels and can fail", () => {
  const rows = outcomeEval(ds);
  assert.equal(rows.length, 3);
  for (const r of rows) {
    assert.equal(r.auto + r.faculty, r.n);
    assert.ok(r.wrong_total > 0, "the generator plants cases the agent gets wrong");
    assert.ok(r.wrong_caught_pct > 0 && r.wrong_caught_pct <= 100);
  }
  assert.ok(rows.some((r) => r.auto_wrong > 0 || r.decision === "AUTO_ACCEPT"));
});

test("planted artifact ids are stable", () => {
  assert.equal(get("A001").outcome, "O1");
  assert.equal(get("A090").outcome, "O3");
});
