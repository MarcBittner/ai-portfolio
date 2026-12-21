import { test } from "node:test";
import assert from "node:assert/strict";
import { Governor, redact, groundingProblems, runEval } from "../src/ai";

const model = (text: string) => async () => ({ text, tier: "t", model: "m" });

test("the eval suite passes every case", async () => {
  const e = await runEval();
  assert.deepEqual(e.rows.filter((r) => !r.pass).map((r) => r.name), []);
});

test("redaction removes card, email and phone", () => {
  const r = redact("card 4242 4242 4242 4242 mail a@b.com call 555-123-4567");
  assert.equal(r.hits.length, 3);
  assert.ok(!/4242|a@b|555/.test(r.text));
});

test("grounding rejects numbers that are not in the facts", () => {
  assert.deepEqual(groundingProblems("Level 6 at 16:15", ["6", "16:15"]), []);
  assert.equal(groundingProblems("50 percent off", ["6"]).length, 1);
});

test("budget: once spent, the model is not called and rules answer", async () => {
  let calls = 0;
  const g = new Governor(100, async () => { calls++; return { text: "Light Golden Brown level 6. A patch test is required.", tier: "t", model: "m" }; });
  const a = await g.ask("colorist", "level 6 warm");
  assert.equal(a.model, false);
  assert.equal(calls, 0);
  assert.equal(g.status().budgetDenials, 1);
});

test("a repeated question is served from cache at zero tokens", async () => {
  const g = new Governor(5000, model("Light Golden Brown at level 6 suits her. A patch test is required 48 hours before color."));
  const first = await g.ask("colorist", "level 6 warm");
  const second = await g.ask("colorist", "level 6 warm");
  assert.ok(first.costTokens > 0);
  assert.equal(second.costTokens, 0);
  assert.equal(g.status().modelCalls, 1);
});

test("gateway failure falls back to rules and says so", async () => {
  const g = new Governor(5000, async () => { throw new Error("rate limited"); });
  const a = await g.ask("guest", "lunch");
  assert.match(a.source, /model unavailable/);
});
