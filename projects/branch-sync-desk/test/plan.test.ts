import { test } from "node:test";
import assert from "node:assert/strict";
import { merge3 } from "../src/merge.js";
import { plan, script } from "../src/plan.js";
import { repo } from "../src/repo.js";

const picks = (prs: number[], target: string, settled = {}) => plan(repo, prs, [target], settled)[0].picks;

test("a change that lost its earlier change conflicts, names it, and the script stops", () => {
  const [branch] = plan(repo, [52], ["release/2.x"]);
  assert.equal(branch.picks[0].state, "conflict");
  assert.deepEqual(branch.picks[0].needs, [49]);
  assert.doesNotMatch(script(branch), /cherry-pick|git push/);
  assert.deepEqual(picks([49, 52], "release/2.x").map((p) => p.state), ["clean", "clean"]);
});

test("a textually clean pick with a missing import is not called clean", () => {
  const [p] = picks([47], "release/1.x");
  assert.equal(p.state, "broken");
  assert.deepEqual(p.needs, [44]);
  assert.equal(picks([47], "release/2.x")[0].state, "clean");
});

test("a settled conflict counts only without marker lines", () => {
  const key = "main|50|src/config.ts";
  const [first] = picks([50], "main");
  assert.equal(first.state, "conflict");
  assert.equal(picks([50], "main", { [key]: first.conflicted["src/config.ts"] })[0].state, "conflict");
  assert.equal(picks([50], "main", { [key]: "export const uploadTimeoutSeconds = 120;\n" })[0].state, "resolved");
});

test("workflow changes are held for a person and present changes are not picked twice", () => {
  assert.match(picks([55], "release/2.x")[0].review[0], /person has to approve/);
  assert.equal(picks([41], "release/2.x")[0].state, "present");
});

test("edits to different lines merge, edits to the same line do not", () => {
  assert.equal(merge3("a\nb\nc\n", "A\nb\nc\n", "a\nb\nC\n").text, "A\nb\nC\n");
  assert.equal(merge3("a\n", "x\n", "y\n").conflicts, 1);
});
