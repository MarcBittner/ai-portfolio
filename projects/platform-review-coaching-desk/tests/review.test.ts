import { test } from "node:test";
import assert from "node:assert/strict";
import { CHANGES } from "../src/data.js";
import { handle } from "../src/app.js";
import { checkNote, checkWaiver, findings, review } from "../src/review.js";
import { roadmap } from "../src/health.js";

const by = (id: string) => CHANGES.find((c) => c.id === id)!;
const ids = (id: string) => findings(by(id)).map((f) => f.ruleId).sort();

test("each seeded change breaks exactly the expected rules", () => {
  assert.deepEqual(ids("PR-412"), ["TF-01", "TF-03"]);
  assert.deepEqual(ids("PR-418"), ["CI-01", "CI-02", "CI-03"]);
  assert.deepEqual(ids("PR-421"), ["K8-01", "K8-02", "K8-03"]);
  assert.deepEqual(ids("PR-425"), ["DB-01", "DB-02"]);
  assert.deepEqual(ids("PR-430"), ["TS-01", "TS-02"]);
  assert.deepEqual(ids("PR-433"), []);
});

test("a security rule cannot be waived, whatever the reason", () => {
  const w = { ruleId: "TF-01", changeId: "PR-412", reason: "x".repeat(40), owner: "Mateo", days: 5 };
  assert.match(checkWaiver(w)!, /never waived/);
  assert.equal(review(by("PR-412"), [w]).verdict, "Block");
});

test("a dated, owned waiver lifts the finding only on its own change", () => {
  const w = { ruleId: "DB-01", changeId: "PR-425", reason: "No reader of the column is deployed yet, confirmed in logs", owner: "Priya", days: 14 };
  assert.equal(review(by("PR-425"), [w]).verdict, "Changes needed");
  assert.equal(review(by("PR-425"), [{ ...w, changeId: "PR-430" }]).verdict, "Block");
  assert.match(checkWaiver({ ...w, days: 90 })!, /expires/);
});

test("the drafted note passes its own check; a vague one does not", () => {
  for (const c of CHANGES) {
    const r = review(c);
    assert.deepEqual(checkNote(r.note, r.findings), [], c.id);
  }
  const r = review(by("PR-418"));
  assert.ok(checkNote("This is sloppy, please be more careful next time, it is not good enough at all.", r.findings).length >= 3);
});

test("API: send is refused for a vague note and bad input is named", () => {
  assert.equal(handle("POST", "/api/send", JSON.stringify({ changeId: "PR-412", note: "fix it" })).status, 409);
  assert.equal(handle("POST", "/api/review", "{").status, 400);
  assert.equal(handle("POST", "/api/review", "{}").status, 400);
  const pasted = handle("POST", "/api/review", JSON.stringify({ path: "a.tf", code: 'actions = ["*"]' }));
  assert.equal((pasted.body as { verdict: string }).verdict, "Block");
});

test("roadmap is ordered by score", () => {
  const scores = roadmap().map((r) => r.score);
  assert.deepEqual(scores, [...scores].sort((a, b) => b - a));
});
