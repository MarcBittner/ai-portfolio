import assert from "node:assert/strict";
import { test } from "node:test";
import { Authorizer, CARDS, DEADLINE_MS } from "../src/engine.ts";
import { evaluate } from "../src/evaluate.ts";
import { check, template } from "../src/explain.ts";
import { runScenario } from "../src/scenarios.ts";
import { createApp } from "../src/server.ts";
import { releaseCheck, reliability } from "../src/traffic.ts";

test("every scenario is correct with protections on", async () => {
  const report = await evaluate();
  assert.equal(report.onPassed, report.total);
});

test("without protections retries double charge, races overspend and slow checks decline good charges", async () => {
  assert.equal((await runScenario("retry", false))!.doubleCharges, 2);
  assert.equal((await runScenario("race", false))!.chargedCents, 24000);
  assert.equal((await runScenario("slow", false))!.decisions[0].reason, "network_timeout");
});

test("many concurrent charges never pass the monthly limit", async () => {
  const auth = new Authorizer(CARDS);
  await Promise.all(Array.from({ length: 50 }, (_, i) => auth.authorize({ key: `k${i}`, cardId: "shopping", merchant: "x", amountCents: 900 })));
  assert.equal(auth.audit().chargedCents, 19800);
});

test("a slow risk check stands in for small charges and declines large ones, inside the deadline", async () => {
  const auth = new Authorizer(CARDS);
  const small = await auth.authorize({ key: "a", cardId: "shopping", merchant: "x", amountCents: 2000 }, 900);
  const large = await auth.authorize({ key: "b", cardId: "shopping", merchant: "x", amountCents: 12000 }, 900);
  assert.equal(small.reason, "approved_stand_in");
  assert.equal(large.reason, "risk_slow");
  assert.ok(small.ms <= DEADLINE_MS && large.ms <= DEADLINE_MS);
});

test("the reliability panel meets every target only with protections on", async () => {
  assert.ok((await reliability(true)).targets.every((t) => t.met));
  assert.ok((await reliability(false)).targets.some((t) => !t.met));
});

test("the release check blocks the rule that would decline good charges", async () => {
  const strict = (await releaseCheck("strict"))!;
  assert.equal(strict.ship, false);
  assert.ok(strict.newlyDeclined > 0);
  assert.equal((await releaseCheck("punct"))!.ship, true);
});

test("a model draft with an invented amount or no decline is rejected", async () => {
  const d = (await runScenario("stolen", true))!.decisions[0];
  assert.equal(check(template(d), d), null);
  assert.match(check("We declined your $99.00 purchase.", d)!, /never gave it/);
  assert.match(check("Your $24.00 purchase went through.", d)!, /declined/);
});

test("the API requires an idempotency key and replays the first answer", async () => {
  const app = await createApp();
  await new Promise<void>((resolve) => app.listen(0, resolve));
  const base = `http://127.0.0.1:${(app.address() as any).port}`;
  const body = JSON.stringify({ card: "shopping", merchant: "x", amountCents: 1000 });
  try {
    assert.equal((await fetch(`${base}/v1/authorizations`, { method: "POST", body })).status, 400);
    const send = async () => (await fetch(`${base}/v1/authorizations`, { method: "POST", body, headers: { "idempotency-key": "t-1" } })).json() as any;
    assert.equal((await send()).replay, false);
    assert.equal((await send()).replay, true);
    assert.equal((await fetch(`${base}/health`)).status, 200);
  } finally {
    app.close();
  }
});
