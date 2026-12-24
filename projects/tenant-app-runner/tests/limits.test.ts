import assert from "node:assert/strict";
import { test } from "node:test";
import { api } from "../src/api.js";
import { APPS, source } from "../src/catalog.js";
import { evaluate } from "../src/eval.js";
import { CEILING, clamp, inspect, mainRisk, ruleLimits, tighten } from "../src/limits.js";
import { parseModel } from "../src/llm.js";

test("each sample app is classified by what it actually does", () => {
  assert.deepEqual(APPS.map((a) => mainRisk(inspect(source(a.id)))), ["memory", "cpu", "traffic", "forbidden"]);
  assert.equal(mainRisk(inspect(source("storefront"))), "none");
});

test("the rule regression set passes in every class", () => {
  for (const [name, c] of Object.entries(evaluate())) assert.equal(c.right, c.total, name);
});

test("each corrected limit says what happened, in the words on the page", () => {
  const r = clamp({ memoryMb: 4096, timeoutMs: "", concurrency: "-3", rps: "abc" }, ruleLimits("none"));
  assert.deepEqual(r.limits, { memoryMb: CEILING.memoryMb, timeoutMs: 500, concurrency: 1, rps: 50 });
  assert.deepEqual(r.clamped, [
    "Memory (MB): you asked for 4096, which is over the plan maximum. 128 was used.",
    "Time per request (ms): the box was empty. The default for this app, 500, was used.",
    "Requests at once: you asked for -3, which is below the minimum. 1 was used.",
    "Requests per second: that was not a number. The default for this app, 50, was used.",
  ]);
  assert.deepEqual(clamp({ ...ruleLimits("cpu") }, ruleLimits("cpu")).clamped, []);
});

test("a model can tighten the rules and cannot loosen them", () => {
  const rules = ruleLimits("cpu");
  assert.deepEqual(tighten(rules, CEILING), rules);
  assert.equal(tighten(rules, { ...CEILING, timeoutMs: 60 }).timeoutMs, 60);
});

test("a model cannot cut the rate below the app's normal traffic, unless traffic is the danger", () => {
  assert.equal(tighten(ruleLimits("memory"), { ...CEILING, rps: 5 }, 15).rps, 15);
  assert.equal(tighten(ruleLimits("cpu"), { ...CEILING, rps: 5 }, 90).rps, 10);
  assert.equal(tighten(ruleLimits("traffic"), { ...CEILING, rps: 5 }).rps, 5);
});

test("unusable model replies are rejected", () => {
  assert.equal(parseModel("I would use plenty of memory"), null);
  assert.equal(parseModel('{"memoryMb":64}'), null);
  assert.ok(parseModel('```json\n{"memoryMb":64,"timeoutMs":100,"concurrency":1,"rps":10}\n```'));
});

test("a refused app is never run", async () => {
  const post = (path: string) => api.request(path, { method: "POST", body: JSON.stringify({ app: "admin-helper" }) });
  assert.equal(((await (await post("/api/deploy")).json()) as { refused: boolean }).refused, true);
  assert.equal((await post("/api/run")).status, 403);
});
