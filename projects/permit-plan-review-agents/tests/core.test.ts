import assert from "node:assert/strict";
import { test } from "node:test";
import { REVISIONS } from "../src/data";
import { Limiter, Run } from "../src/engine";
import { groundingProblem, factsPrompt } from "../src/llm";
import { findingId, judge, occupantLoad, reachableExits, runAgent } from "../src/rules";
import { diff, review, wordFinding } from "../src/workflow";

const noSleep = async () => {};
const A = REVISIONS[0], B = REVISIONS[1];

test("a step that fails twice succeeds on the third attempt; a step that never succeeds is reported, not thrown", async () => {
  const run = new Run("t", { ok: 2, dead: 99 }, noSleep);
  const ok = await run.step("ok", () => 7, { retries: 2, backoffMs: 1 });
  assert.deepEqual(ok, { ok: true, value: 7 });
  assert.deepEqual(run.events.filter((e) => e.key === "ok").map((e) => e.status), ["retry", "retry", "ok"]);
  const dead = await run.step("dead", () => 1, { retries: 2, backoffMs: 1 });
  assert.equal(dead.ok, false);
  assert.equal(run.events.filter((e) => e.key === "dead").length, 3);
});

test("a finished step never executes twice, even across resume", async () => {
  let calls = 0;
  const run = new Run("t", {}, noSleep);
  await run.step("s", () => ++calls, { retries: 0, backoffMs: 1 });
  const again = run.resume();
  const r = await again.step("s", () => ++calls, { retries: 0, backoffMs: 1 });
  assert.equal(calls, 1);
  assert.deepEqual(r, { ok: true, value: 1 });
  assert.equal(again.events[0].status, "cached");
});

test("the limiter never runs more than its limit at once", async () => {
  const lim = new Limiter(2);
  let active = 0, peak = 0;
  await Promise.all([1, 2, 3, 4, 5].map(() => lim.run(async () => { active++; peak = Math.max(peak, active); await new Promise((r) => setTimeout(r, 5)); active--; })));
  assert.equal(peak, 2);
});

test("an agent that stays down makes the review INCOMPLETE and its findings are absent, not zero", async () => {
  const r = await review(new Run("t", { "agent:egress": 99 }, noSleep), A);
  assert.equal(r.status, "INCOMPLETE");
  assert.deepEqual(r.notReviewed, ["egress"]);
  assert.ok(r.findings.length > 0 && r.findings.every((f) => f.agent !== "egress"));
});

test("a fully clean plan reports NO FINDINGS only when every agent ran", async () => {
  const clean = { ...A, building: { x: 10, y: 30, w: 60, h: 40 }, heightFt: 30, rooms: A.rooms.map((x) => ({ ...x, turningIn: x.turningIn ? 60 : undefined, h: x.use === "corridor" ? 4 : x.h })), doors: [...B.doors.map((d) => ({ ...d, clearIn: Math.max(d.clearIn, 36) })), { id: "D10", a: "R4", b: "outside", x: 60, y: 7, clearIn: 36 }], ramps: [{ id: "Entrance ramp", riseIn: 30, runFt: 40 }] };
  const r = await review(new Run("t", {}, noSleep), clean);
  assert.deepEqual(r.findings.map((f) => f.rule + f.element), []);
  assert.equal(r.status, "NO FINDINGS");
});

test("finding ids are stable across revisions and differ by rule or element", () => {
  assert.equal(findingId("A-1", "D4"), findingId("A-1", "D4"));
  assert.notEqual(findingId("A-1", "D4"), findingId("A-1", "D5"));
  assert.notEqual(findingId("A-1", "D4"), findingId("E-1", "D4"));
});

test("occupant load rounds up and the training room reaches one exit in Rev A and two in Rev B", () => {
  assert.equal(occupantLoad(A.rooms.find((r) => r.id === "R6")!), 75);
  assert.equal(occupantLoad(A.rooms.find((r) => r.id === "C1")!), 0);
  assert.equal(reachableExits(A, "R6"), 1);
  assert.equal(reachableExits(B, "R6"), 2);
});

test("a judgment call stays a judgment call: within 2% of the limit, never a violation", () => {
  assert.equal(judge(0.08475, 1 / 12, "max"), "judgment");
  assert.ok(runAgent("accessibility", B).some((f) => f.verdict === "judgment"));
});

test("the model sentence must state both numbers and invent none", () => {
  const f = runAgent("accessibility", A).find((x) => x.rule === "A-1")!;
  assert.ok(factsPrompt(f).includes("D4"));
  assert.equal(groundingProblem("Door D4 is 30 in clear but the minimum is 32 in.", f), null);
  assert.match(groundingProblem("Door D4 is 30 in and the minimum is 36 in.", f)!, /missing/);
  assert.match(groundingProblem("Door D4 is 30 in, minimum 32 in, penalty 500.", f)!, /invented/);
});

test("model comments: grounded ones are used, ungrounded ones fall back to the template and say why", async () => {
  const run = new Run("t", {}, noSleep);
  const f = (await review(run, A)).findings.find((x) => x.rule === "A-1")!;
  const bad = await wordFinding(run, A, f, async () => ({ text: "Nothing to see here.", tier: "x", label: "Test model" }));
  assert.equal(bad.source, "template");
  assert.match(bad.note, /rejected/);
  const run2 = new Run("t2", {}, noSleep);
  const f2 = (await review(run2, A)).findings.find((x) => x.rule === "A-1")!;
  const good = await wordFinding(run2, A, f2, async () => ({ text: "Door D4 is 30 in against 32 in.", tier: "fallback", label: "Test model" }));
  assert.equal(good.source, "model");
  assert.equal(good.tier, "Test model");
});

test("a failed model step does not fail the review, and a second ask is served from the run, not the model", async () => {
  const run = new Run("t", {}, noSleep);
  const r = await review(run, A);
  const f = r.findings[0];
  let calls = 0;
  const boom = async () => { calls++; throw new Error("gateway answered 500"); };
  const c = await wordFinding(run, A, f, boom);
  assert.equal(c.source, "template");
  assert.match(c.note, /failed/);
  assert.equal(calls, 2);
  const ok = async () => { calls++; return { text: "Door D4 is 30 in against 32 in.", tier: "t", label: "L" }; };
  const f4 = r.findings.find((x) => x.rule === "A-1")!;
  await wordFinding(run, A, f4, ok);
  await wordFinding(run, A, f4, ok);
  assert.equal(calls, 3);
});

test("diff between Rev A and Rev B", async () => {
  const a = await review(new Run("a", {}, noSleep), A);
  const b = await review(new Run("b", {}, noSleep), B);
  const d = diff(a, b);
  assert.equal(d.resolved.length, 7);
  assert.equal(d.persisting.length, 1);
  assert.deepEqual(d.added.map((f) => f.rule), ["Z-4"]);
  assert.equal(d.changed[0].finding.rule, "A-3");
});
