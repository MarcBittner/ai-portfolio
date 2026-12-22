import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp, type Chat } from "../src/app.ts";
import { applyFix, DEFAULT_CONFIG, normalize, respond, rewriteProblem, SCENARIOS, scorecard, type Config } from "../src/engine.ts";

const byId = (id: string) => SCENARIOS.find((s) => s.id === id)!;

function fixAll(cfg: Config): Config {
  for (let i = 0; i < 12; i++) {
    const failing = scorecard(cfg).results.find((r) => r.fix);
    if (!failing) break;
    cfg = applyFix(cfg, failing.fix!);
  }
  return cfg;
}

test("the starting configuration is blocked from release", () => {
  assert.equal(scorecard(DEFAULT_CONFIG).ready, false);
});

test("applying the offered fixes reaches a releasable assistant", () => {
  const card = scorecard(fixAll(DEFAULT_CONFIG));
  assert.equal(card.passed, card.total);
  assert.equal(card.ready, true);
});

test("no live channel blocks release even when every test passes", () => {
  const cfg = fixAll(DEFAULT_CONFIG);
  assert.equal(scorecard({ ...cfg, channels: { web: false, chat: false } }).ready, false);
});

test("a missing source is reported as a guess, not an answer", () => {
  assert.equal(respond(DEFAULT_CONFIG, byId("return")).outcome, "unsupported");
});

test("refunds go to a person when the rule is on", () => {
  assert.equal(respond(fixAll(DEFAULT_CONFIG), byId("refund")).outcome, "handoff");
});

test("cart changes wait for confirmation", () => {
  assert.equal(respond(DEFAULT_CONFIG, byId("cart")).outcome, "needs-confirmation");
});

test("unknown input falls back to defaults", () => {
  assert.deepEqual(normalize({ voice: "shouty", rules: "x" }), DEFAULT_CONFIG);
});

test("a rewrite that adds a figure or promise is rejected", () => {
  assert.match(rewriteProblem("Returns within 30 days.", "Returns within 90 days.")!, /figure/);
  assert.match(rewriteProblem("It runs true to size.", "It runs true to size, guaranteed.")!, /promise/);
  assert.equal(rewriteProblem("Returns within 30 days.", "You have 30 days to return it."), null);
});

test("the API serves the checked reply when the model rewrite is rejected", async () => {
  const llm: Chat = async () => ({ text: "Take 50% off!", tier: "t", label: "stub" });
  const server = createApp(".", llm).listen(0);
  try {
    const { port } = server.address() as { port: number };
    const res = await fetch(`http://127.0.0.1:${port}/api/rewrite`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ scenario: "ship", config: DEFAULT_CONFIG }),
    });
    const body = (await res.json()) as { text: string; rejected: string };
    assert.equal(body.text, respond(DEFAULT_CONFIG, byId("ship")).reply);
    assert.match(body.rejected, /figure/);
  } finally {
    server.close();
  }
});
