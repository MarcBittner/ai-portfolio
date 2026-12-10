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

test("asked limits are clamped to the plan and reported", () => {
  const r = clamp({ memoryMb: 4096, timeoutMs: 1, rps: "abc" }, ruleLimits("none"));
  assert.equal(r.limits.memoryMb, CEILING.memoryMb);
  assert.equal(r.limits.timeoutMs, 50);
  assert.equal(r.limits.rps, 50);
  assert.equal(r.clamped.length, 2);
});

test("a model can tighten the rules and cannot loosen them", () => {
  const rules = ruleLimits("cpu");
  assert.deepEqual(tighten(rules, CEILING), rules);
  assert.equal(tighten(rules, { ...CEILING, timeoutMs: 60 }).timeoutMs, 60);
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
