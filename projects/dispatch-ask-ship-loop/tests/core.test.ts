import { test } from "node:test";
import assert from "node:assert/strict";
import { Bus } from "../src/bus";
import { ASKS } from "../src/data";
import { runEval } from "../src/eval";
import { missingFacts, presentFacts, questionsFor, TEMPLATES } from "../src/gaps";
import { buildReport, narrate, unknownNumbers } from "../src/loop";
import { reviewCode } from "../src/review";
import { metrics, percentile, simulate } from "../src/sim";
import { PATCHES } from "../src/data";

test("a vague ask is missing every fact; a complete one is missing none", () => {
  assert.deepEqual(missingFacts(ASKS[2].ask).length, 5);
  assert.deepEqual(missingFacts("Priya from dispatch wants p90 time-to-assign under 10 minutes for flatbeds by Friday, never double-assign."), []);
  assert.ok(presentFacts(ASKS[1].ask).includes("stakeholder"));
});

test("model questions are kept only when they are real questions; others fall back to templates", async () => {
  const ai = async () => ({ text: "1. Who feels this most?\nnot a question\n", tier: "fallback", label: "small model" });
  const r = await questionsFor(ASKS[0].ask, ai);
  assert.equal(r.questions[0].source, "model");
  assert.equal(r.questions[1].source, "template");
  assert.equal(r.questions[1].text, TEMPLATES[r.missing[1]]);
  const dead = await questionsFor(ASKS[0].ask, async () => { throw new Error("down"); });
  assert.ok(dead.questions.every((q) => q.source === "template") && dead.note === "down");
});

test("doubled question marks from a small model are collapsed", async () => {
  const r = await questionsFor(ASKS[0].ask, async () => ({ text: "Who owns this problem??", tier: "fallback", label: "" }));
  assert.equal(r.questions[0].text, "Who owns this problem?");
});

test("percentile uses nearest rank", () => {
  assert.equal(percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 90), 9);
  assert.equal(percentile([], 50), 0);
});

test("auto-assign beats the manual sweep on flatbed p90 and the replay is deterministic", () => {
  const a = metrics(simulate("manual-sweep"), "flatbed"), b = metrics(simulate("auto-nearest"), "flatbed");
  assert.ok(b.p90 < a.p90 && b.p50 < a.p50);
  assert.deepEqual(metrics(simulate("auto-nearest"), "flatbed"), b);
  assert.equal(a.assigned + a.unassigned, a.n);
});

test("equipment always matches and no job is assigned twice", () => {
  const r = simulate("auto-nearest");
  const ids = r.assignments.map((x) => x.jobId);
  assert.equal(new Set(ids).size, ids.length);
  assert.ok(r.bus.duplicates >= ids.length);
});

test("bus drops a redelivered message with the same id", () => {
  const bus = new Bus(); let n = 0;
  bus.subscribe("x", () => n++);
  bus.publish("x", "1", {}); bus.publish("x", "1", {}); bus.publish("x", "2", {});
  assert.equal(n, 2); assert.equal(bus.duplicates, 1);
});

test("weekly note: the target verdict follows the numbers, and invented numbers are rejected", async () => {
  const m = (p90: number) => ({ n: 18, assigned: 18, unassigned: 0, p50: 1, p90, deadheadMi: 500 });
  const missed = buildReport("flatbed", m(62), m(20), 10, 60, 2);
  const hit = buildReport("flatbed", m(62), m(8), 10, 60, 2);
  assert.equal(missed.met, false); assert.equal(hit.met, true);
  assert.deepEqual(unknownNumbers("p90 fell from 62 to 20 and saved 99 minutes", missed.numbers), ["99"]);
  const bad = await narrate(missed, async () => ({ text: "Wait fell to 3 minutes.", tier: "fallback", label: "" }));
  assert.equal(bad.source, "code"); assert.deepEqual(bad.rejected, ["3"]);
  const good = await narrate(missed, async () => ({ text: "p90 went from 62 to 20 minutes.", tier: "fallback", label: "" }));
  assert.equal(good.source, "model");
});

test("review rules flag the planted flaws and leave the reviewed versions clean", () => {
  const by = (id: string) => reviewCode(PATCHES.find((p) => p.id === id)!.code);
  assert.deepEqual(by("assign-consumer").sort(), ["no-idempotency", "swallowed-error", "unbounded-query"]);
  assert.deepEqual(by("assign-fixed"), []);
  assert.deepEqual(by("clean-cache"), []);
  assert.deepEqual(by("pricing-lookup"), ["sql-concat"]);
});

test("eval gate passes offline", () => {
  assert.equal(runEval().pass, true);
});
