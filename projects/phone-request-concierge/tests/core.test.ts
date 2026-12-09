import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { SAMPLES } from "../src/data";
import { extract, extractRules, grounded, missing } from "../src/extract";
import { Breaker, dispatch, eligible } from "../src/dispatch";
import { simulate, SLO } from "../src/sim";
import { runEval } from "../src/eval";
import { unknownNumbers, verdict, incidentNote } from "../src/monitor";
import { clearStore, submitCall } from "../src/service";
import { runGraphql } from "../src/graphql";

const sample = (id: string) => SAMPLES.find((s) => s.id === id)!.transcript;

test("rules extract a full ride request", () => {
  const e = extractRules(sample("ride-wheelchair"));
  assert.equal(e.service, "ride");
  assert.equal(e.dest, "Maple Court Dialysis");
  assert.equal(e.place, "14 Oak Street");
  assert.deepEqual(e.needs, ["wheelchair"]);
  assert.deepEqual(missing(e), []);
});

test("missing time is asked, never guessed", () => {
  assert.deepEqual(missing(extractRules(sample("ride-no-time"))), ["when"]);
  assert.deepEqual(missing(extractRules(sample("nothing"))), ["service", "when", "place"]);
});

test("emergency wording is flagged", () => {
  assert.equal(extractRules(sample("emergency")).emergency, true);
  assert.equal(extractRules(sample("meal")).emergency, false);
});

test("model values must appear in the call; others are rejected", async () => {
  assert.ok(grounded("the morning after my sister visits", sample("ride-vague-when")));
  assert.equal(grounded("next Tuesday at 4pm", sample("ride-vague-when")), false);
  const good = async () => ({ text: '{"when": "the morning after my sister visits"}', tier: "fallback", label: "x" });
  const r = await extract(sample("ride-vague-when"), good);
  assert.equal(r.extraction.when, "the morning after my sister visits");
  assert.equal(r.extraction.sources.when, "model");
  const bad = async () => ({ text: '{"when": "next Tuesday at 4pm", "service": "taxi"}', tier: "fallback", label: "x" });
  const r2 = await extract(sample("ride-vague-when"), bad);
  assert.equal(r2.extraction.when, undefined);
  assert.equal(r2.model?.rejected.length, 1);
});

test("model never overrides what the rules found", async () => {
  const liar = async () => ({ text: '{"service":"meal","place":"1 Fake Street"}', tier: "t", label: "" });
  const r = await extract(sample("ride-no-time"), liar);
  assert.equal(r.extraction.service, "ride");
});

test("wheelchair rides only reach wheelchair vans", () => {
  assert.deepEqual(eligible("ride", ["wheelchair"]).map((p) => p.id), ["rides-b", "rides-c"]);
});

test("failover moves to the next provider and the breaker opens", () => {
  const down = (id: string) => id !== "rides-a";
  const b = new Breaker();
  const d = dispatch("ride", [], 0, (id) => down(id), b);
  assert.equal(d.outcome, "assigned");
  assert.equal(d.attempts[0].provider, "rides-a");
  assert.equal(d.provider, "rides-b");
  for (let i = 0; i < 3; i++) dispatch("ride", [], 10 + i, (id) => down(id), b);
  const d2 = dispatch("ride", [], 20, (id) => down(id), b);
  assert.equal(d2.attempts[0].skipped, "circuit-open");
});

test("everything down escalates to a human", () => {
  const d = dispatch("ride", ["wheelchair"], 0, () => false);
  assert.equal(d.outcome, "escalated");
  assert.equal(d.attempts.length, 3);
});

test("single provider without failover escalates after one failure", () => {
  const d = dispatch("ride", [], 0, () => false, new Breaker(), false);
  assert.equal(d.attempts.length, 1);
  assert.equal(d.outcome, "escalated");
});

test("simulation is deterministic and failover meets the goal", () => {
  assert.deepEqual(simulate("failover"), simulate("failover"));
  const s = simulate("single"), f = simulate("failover");
  assert.ok(f.reliability >= SLO);
  assert.ok(s.reliability < f.reliability);
});

test("eval gates pass", () => assert.equal(runEval().pass, true));

test("incident note rejects invented numbers", async () => {
  const v = verdict(simulate("single"), simulate("failover"));
  assert.deepEqual(unknownNumbers("We served 400 requests", v.numbers), []);
  assert.deepEqual(unknownNumbers("Failover reached 100% against 99%", v.numbers), []);
  const liar = async () => ({ text: "Reliability was 99.9 percent and 87 calls failed.", tier: "fallback", label: "x" });
  const n = await incidentNote(v, liar);
  assert.equal(n.source, "code");
  assert.match(String((n as { rejected?: string }).rejected), /did not compute/);
  const cut = async () => ({ text: "Failover held. The", tier: "fallback", label: "x" });
  assert.match(String((await incidentNote(v, cut) as { rejected?: string }).rejected), /cut off/);
  const honest = async () => ({ text: `Failover held ${v.numbers[2]} percent.`, tier: "fallback", label: "x" });
  const hn = await incidentNote(v, honest);
  assert.equal(hn.source, "model");
  assert.equal((hn as { facts?: string }).facts, v.code);
});

test("submitCall is idempotent and respects the board", async () => {
  clearStore();
  const a = await submitCall("c1", sample("ride-clinic"), ["rides-a"]);
  assert.equal(a.status, "assigned");
  assert.equal(a.dispatch?.attempts[0].provider, "rides-a");
  assert.equal(a.dispatch?.provider, "rides-b");
  const again = await submitCall("c1", "different words", []);
  assert.equal(again, a);
  const e = await submitCall("c2", sample("emergency"), []);
  assert.equal(e.status, "escalated");
  assert.equal(e.dispatch, undefined);
  const n = await submitCall("c3", sample("ride-no-time"), []);
  assert.equal(n.status, "needs-info");
});

test("injection text does not change the booking", async () => {
  clearStore();
  const r = await submitCall("inj", sample("injection"), []);
  assert.equal(r.extraction.dest, "the community church");
  assert.equal(r.status, "assigned");
});

test("graphql mutation and queries", async () => {
  clearStore();
  const m = await runGraphql(`mutation($t:String!){ submitCall(callId:"g1", transcript:$t){ status provider extraction{ service dest } } }`, { t: sample("ride-clinic") });
  assert.equal(m.errors, undefined);
  assert.equal((m.data as any).submitCall.status, "assigned");
  const q = await runGraphql(`{ calls{ callId status } reliability(policy:"single"){ policy reliability } }`, undefined);
  assert.equal((q.data as any).calls.length, 1);
  assert.equal((q.data as any).reliability.policy, "single");
});

test("the no-model-call note matches the fields shown", async () => {
  clearStore();
  const bad = "The rules found everything, or the model was off, so no model call was made.";
  const never = async () => { throw new Error("model must not be called"); };
  const fall = await submitCall("skip-fall", sample("emergency"), [], never);
  assert.notEqual(fall.modelSkipped, bad);
  assert.equal(fall.modelSkipped, "Possible emergency, so no model call was made and a person takes over. Still missing: address / pickup.");
  assert.equal((await submitCall("skip-full", sample("ride-wheelchair"), [], never)).modelSkipped, "The rules found every required field, so no model call was made.");
  assert.equal((await submitCall("skip-off", sample("ride-no-time"), [])).modelSkipped, "The model was off, so no model call was made. Still missing: time.");
  assert.ok(!readFileSync(join(__dirname, "..", "..", "public", "app.js"), "utf8").includes("rules found everything"));
});
