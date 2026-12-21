import { test } from "node:test";
import assert from "node:assert/strict";
import { checkInitiative, findCycle, sampleInitiative } from "../src/initiative";
import { reviewChange, SAMPLE_CHANGE } from "../src/review";
import { Board } from "../src/board";
import { Api } from "../src/router";

test("the sample initiative passes", () => {
  assert.equal(checkInitiative(sampleInitiative()).verdict, "pass");
});

test("a team with no owner blocks; an owner that was never recorded asks for info instead", () => {
  const i = sampleInitiative();
  i.teams[0].owner = null;
  assert.equal(checkInitiative(i).verdict, "block");
  delete i.teams[0].owner;
  assert.equal(checkInitiative(i).verdict, "needs-info");
});

test("a dependency without a contract blocks, and a long-blocked one escalates", () => {
  const i = sampleInitiative();
  i.deps[1].contract = false;
  assert.equal(checkInitiative(i).findings[0].rule, "agreed-contract");
  i.deps[1].contract = true;
  i.deps[1].blockedDays = 5;
  const r = checkInitiative(i);
  assert.equal(r.verdict, "review");
  assert.match(r.findings[0].fix, /Escalate/);
});

test("a circular dependency is found and named", () => {
  const i = sampleInitiative();
  i.deps.push({ from: "identity", to: "data-pipeline", contract: true });
  assert.deepEqual(findCycle(i.deps)?.length, 5);
  assert.ok(checkInitiative(i).findings.some((f) => f.rule === "no-cycle" && f.verdict === "block"));
});

test("review notes put must-fix first and cite the line", () => {
  const r = reviewChange(SAMPLE_CHANGE);
  assert.equal(r.notes[0].severity, "must");
  assert.equal(r.notes[0].rule, "unhandled-fetch");
  assert.equal(r.notes[0].line, 4);
  assert.deepEqual(r.notes.map((n) => n.rule).sort(), ["any-type", "console-log", "index-as-key", "unhandled-fetch"]);
  assert.equal(reviewChange("const x = 1;").notes.length, 0);
});

test("a card cannot skip a stage or pass a gate whose fact is missing", () => {
  const b = new Board();
  assert.match(b.move("INT-5", "test").reasons[0], /one stage at a time/);
  const r = b.move("INT-5", "build");
  assert.equal(r.ok, false);
  assert.match(r.reasons[0], /contract/);
  b.set("INT-5", "contract", true);
  assert.equal(b.move("INT-5", "build").ok, true);
});

test("deploying needs both an alert and a rollback; the reasons list every gap", () => {
  const b = new Board();
  const r = b.move("INT-4", "deployed");
  assert.equal(r.reasons.length, 2);
  b.set("INT-4", "alert", true);
  b.set("INT-4", "rollback", true);
  assert.equal(b.move("INT-4", "deployed").ok, true);
  assert.equal(b.summary().done, 5);
});

test("sprint load above capacity is flagged", () => {
  const b = new Board();
  assert.equal(b.summary().overCapacity, false);
  b.cards.push({ ...b.cards[0], id: "X", points: 10 });
  assert.equal(b.summary().overCapacity, true);
});

test("the HTTP layer returns 409 for a refused move and 422 for a bad body", () => {
  const a = new Api();
  assert.equal(a.handle("POST", "/api/board/INT-5/move", { to: "build" }).status, 409);
  assert.equal(a.handle("POST", "/api/review", {}).status, 422);
  assert.equal(a.handle("POST", "/api/initiative/check", { teams: [] }).status, 422);
  assert.equal(a.handle("GET", "/health", undefined).status, 200);
});
