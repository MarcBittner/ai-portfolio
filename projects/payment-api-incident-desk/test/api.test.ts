import test from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/app.ts";
import { NO_FIXES } from "../src/api.ts";
import { replay } from "../src/replay.ts";

const COUNT = 12_000;
const broken = replay(NO_FIXES, COUNT);
const harbor = (r: typeof broken) => r.institutions.find((i) => i.id === "harbor")!;

test("retries without a bank idempotency key debit borrowers twice", () => {
  assert.ok(harbor(broken).doubleDebits > 0);
  assert.equal(broken.doubleDebits, harbor(broken).doubleDebits);
});

test("sending the key on retries removes every double debit", () => {
  assert.equal(replay({ ...NO_FIXES, idempotency: true }, COUNT).doubleDebits, 0);
});

test("one slow bank slows the healthy ones until the breaker is on", () => {
  assert.ok(broken.healthyP95Ms > 1000, `p95 ${broken.healthyP95Ms}`);
  const fixed = replay({ ...NO_FIXES, breaker: true }, COUNT);
  assert.ok(fixed.healthyP95Ms < 500, `p95 ${fixed.healthyP95Ms}`);
  assert.ok(fixed.queued > 0);
});

test("the API requires an idempotency key and answers a repeat with the same payment", async (t) => {
  const server = createApp().listen(0);
  t.after(() => server.close());
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const pay = (headers: Record<string, string>, amount = 4200) =>
    fetch(`${base}/v1/payments`, {
      method: "POST",
      headers: { "content-type": "application/json", ...headers },
      body: JSON.stringify({ account_id: "acc_bluefin_1", amount_cents: amount }),
    });

  assert.equal((await pay({})).status, 400);
  assert.equal((await pay({ "idempotency-key": "bad-amount" }, -1)).status, 422);
  const first = (await (await pay({ "idempotency-key": "abc" })).json()) as { payment_id: string; code: string };
  const again = (await (await pay({ "idempotency-key": "abc" })).json()) as { payment_id: string; code: string };
  assert.equal(again.payment_id, first.payment_id);
  assert.equal(again.code, "idempotent_replay");
  assert.equal((await fetch(`${base}/v1/accounts/acc_nobank_1/liabilities`)).status, 404);
});
