import assert from "node:assert/strict";
import { test } from "node:test";
import { classifyWithModel, explain } from "../src/explain";
import { Finding } from "../src/reconcile";

const f: Finding = { id: "x", kind: "stale_push", sku: "POSTER-A2", channel: "marketplace-b", title: "t", escalate: false, repairs: [], evidence: ["4 calls refused"], facts: { sku: "POSTER-A2", channel: "Marketplace B", shown: 10, true_count: 5, rejected_attempts: 4 } };
const answer = (text: string) => async () => ({ text, tier: "fallback", label: "small model" });

test("a model sentence whose numbers all come from the evidence is accepted and labelled", async () => {
  const e = await explain(f, answer("Marketplace B still shows 10 but 5 are left after 4 refused updates."));
  assert.equal(e.by, "model");
  assert.equal(e.tier, "fallback");
});

test("a model sentence with an invented number is replaced by the template", async () => {
  const e = await explain(f, answer("Marketplace B shows 10 but 7 are left."));
  assert.equal(e.by, "template");
  assert.match(e.note ?? "", /7/);
});

test("a failing model falls back to the template without throwing", async () => {
  const e = await explain(f, async () => { throw new Error("gateway answered 503"); });
  assert.equal(e.by, "template");
  assert.match(e.note ?? "", /unavailable/);
});

test("note classification accepts only the allowed causes", async () => {
  assert.equal((await classifyWithModel("sells by the carton", answer("pack_size_mapping"))).cause, "pack_size_mapping");
  const bad = await classifyWithModel("sells by the carton", answer("probably fraud"));
  assert.equal(bad.cause, "unknown");
  assert.ok(bad.error);
});
