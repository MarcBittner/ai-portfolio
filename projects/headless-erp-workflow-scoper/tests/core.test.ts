import { test } from "node:test";
import assert from "node:assert/strict";
import { SAMPLES } from "../src/data";
import { Tenant, effectsFor } from "../src/engine";
import { productize } from "../src/library";
import { parseAsk, openQuestions } from "../src/parser";
import { isRule, parseLine, ruleKey } from "../src/rules";
import { run } from "../src/schema";
import { scope } from "../src/scoper";

test("parser reads thresholds, channels and accounting system", () => {
  const keys = parseAsk(SAMPLES[0].ask).map(ruleKey);
  assert.deepEqual(keys, ["order.placed|channel=wholesale & total>5000|hold_for_approval|finance", "order.shipped|channel=wholesale|post_invoice|qbo"]);
});

test("parser abstains on a vague ask", () => {
  assert.equal(parseAsk("We want the ERP to feel faster.").length, 0);
});

test("model lines: invented number, action and argument are rejected", () => {
  const ask = SAMPLES[0].ask;
  assert.ok(isRule(parseLine("order.placed | total>5000 | hold_for_approval | finance", ask, "model")));
  for (const bad of ["order.placed | total>9999 | hold_for_approval | finance", "order.placed | always | refund | finance", "order.shipped | always | post_invoice | sap", "nonsense"]) {
    assert.ok(!isRule(parseLine(bad, ask, "model")), bad);
  }
});

test("scope keeps parser rules when the model is wrong and merges valid new model rules", async () => {
  const s = await scope(SAMPLES[0].ask, async () => ({ text: "order.placed | country=CA | add_line | duties\norder.placed | always | refund | x", tier: "fallback", label: "small model" }));
  assert.equal(s.rules.length, 3);
  assert.equal(s.rules[2].source, "model");
  assert.equal(s.rejected.length, 1);
});

test("scope survives a model failure", async () => {
  const s = await scope(SAMPLES[0].ask, async () => { throw new Error("down"); });
  assert.equal(s.rules.length, 2);
  assert.ok(s.model && "error" in s.model);
});

test("engine applies rules to seed orders", () => {
  const t = new Tenant();
  t.rules = parseAsk(SAMPLES[0].ask);
  const held = t.orders.filter((o) => t.status(o) === "on hold").map((o) => o.id);
  assert.deepEqual(held, ["SO-1001", "SO-1003", "SO-1008"]);
  assert.equal(effectsFor(t.orders[1], t.rules).length, 0);
});

test("duties line is 8% of the order total for Canadian orders", () => {
  const t = new Tenant();
  t.rules = parseAsk("Canadian orders need a duties line added.");
  const e = effectsFor(t.orders.find((o) => o.id === "SO-1005")!, t.rules);
  assert.match(e[0].detail, /\+\$19\.20/);
});

test("graphql: query and approve a hold", async () => {
  const t = new Tenant();
  t.rules = parseAsk(SAMPLES[0].ask);
  const q = await run(t, '{ orders(status: "on hold") { id } }');
  assert.equal((q.data!.orders as unknown[]).length, 3);
  const m = await run(t, 'mutation { decideHold(orderId: "SO-1001", approve: true) { id status } }');
  assert.equal((m.data!.decideHold as { status: string }).status, "shipped");
  const again = await run(t, 'mutation { decideHold(orderId: "SO-1001", approve: true) { id } }');
  assert.ok(again.errors);
});

test("graphql rejects oversized queries and unknown fields", async () => {
  const t = new Tenant();
  await assert.rejects(run(t, "x".repeat(5000)));
  assert.ok((await run(t, "{ nope }")).errors);
});

test("productize flags bespoke rules", () => {
  const fit = productize(parseAsk("Ship marketplace orders via FedEx as soon as they arrive."));
  assert.equal(fit[0].module, null);
  assert.ok(productize(parseAsk(SAMPLES[0].ask)).every((f) => f.module));
});

test("open questions for missing details", () => {
  const rules = parseAsk("Hold orders for approval. Sync invoice when it ships.");
  assert.ok(openQuestions(rules, "Hold orders for approval. Sync invoice when it ships.").length >= 3);
});
