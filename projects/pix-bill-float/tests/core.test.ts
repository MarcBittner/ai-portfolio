import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { parseBrCode } from "../src/brcode.js";
import { BUSINESSES, businessById, sampleCode } from "../src/business.js";
import { decide, feeFor, limitFor } from "../src/credit.js";
import { explain, mask, ruleText, unmask } from "../src/explain.js";
import { Ledger } from "../src/ledger.js";
import { Conflict, Session } from "../src/session.js";
import { server } from "../src/server.js";

const padaria = businessById("padaria");
const code = sampleCode(padaria);
const clean = { openCents: 0, overdue: false, onTime: 9, late: 0, today: 0 };

test("a Pix code round-trips and a tampered amount is refused", () => {
  assert.equal(parseBrCode(code).amountCents, 180_000);
  assert.throws(() => parseBrCode(code.replace("1800.00", "1000.00")), /check digits/);
  assert.throws(() => parseBrCode("hello"), /not a Pix/);
});

test("terms never exceed 10 days", () => {
  assert.throws(() => decide(padaria, clean, 1000, 11), /1 to 10/);
  assert.throws(() => decide(padaria, clean, 1000, 0));
});

test("fee rounds up in whole centavos", () => {
  assert.equal(feeFor(1, 1), 1);
  assert.equal(feeFor(180_000, 10), 5400);
});

test("limit grows with on-time repayment and shrinks when late", () => {
  assert.ok(limitFor(padaria, 9, 0) > limitFor(padaria, 2, 0));
  assert.ok(limitFor(padaria, 9, 2) < limitFor(padaria, 9, 0));
});

test("overdue or oversize requests are declined with the failing rule", () => {
  assert.equal(decide(padaria, clean, 180_000, 10).approved, true);
  assert.equal(decide(padaria, { ...clean, overdue: true }, 1000, 5).approved, false);
  const salon = businessById("salao");
  const d = decide(salon, { ...clean, onTime: 0 }, salon.bill.cents, 10);
  assert.equal(d.approved, false);
  assert.ok(d.checks.some((c) => !c.ok && c.rule === "Within available limit"));
});

test("a double tap sends one Pix; a reused key for another payment is a conflict", () => {
  const s = new Session("padaria");
  const first = s.pay(code, 10, "key-00000001");
  const second = s.pay(code, 10, "key-00000001");
  assert.equal(second.replayed, true);
  assert.equal(second.loan.id, first.loan.id);
  assert.equal(s.ledger.entries.length, 1);
  assert.throws(() => s.pay(code, 5, "key-00000001"), Conflict);
  assert.throws(() => s.pay(code, 10, "key-00000002"), /already been paid/);
});

test("a repeated repayment notice moves money once and the ledger balances", () => {
  const s = new Session("padaria");
  const { loan } = s.pay(code, 10, "key-00000001");
  s.advance(8);
  const balance = s.balanceCents;
  assert.equal(s.repaymentWebhook("E1", loan.id).applied, true);
  assert.equal(s.repaymentWebhook("E1", loan.id).applied, false);
  assert.equal(balance - s.balanceCents, 185_400);
  assert.equal(s.ledger.balance("receivable"), 0);
  assert.equal(s.ledger.balance("settlement"), 5400);
  assert.equal(s.onTime, 10);
});

test("missing the due day marks the loan overdue and pauses credit", () => {
  const s = new Session("padaria");
  s.pay(code, 4, "key-00000001");
  s.advance(5);
  assert.equal(s.loans[0]?.status, "overdue");
  assert.equal(s.view().availableCents, 0);
});

test("an unbalanced entry is rejected", () => {
  assert.throws(() => new Ledger().post({ ref: "x", lines: [{ account: "receivable", cents: 1 }] }), /unbalanced/);
});

test("a model answer that changes a number is discarded", async () => {
  const d = decide(padaria, clean, 180_000, 10);
  const { masked, amounts } = mask(ruleText(d));
  assert.equal(unmask(masked, masked, amounts), ruleText(d));
  assert.equal(unmask("Pay [A] in 10 days.", masked, amounts), null);
  const lying = (async () => new Response(JSON.stringify({ choices: [{ message: { content: "Approved. You pay R$ 1,00." } }] }))) as typeof fetch;
  const out = await explain(d, "http://gateway.test", lying);
  assert.equal(out.text, ruleText(d));
  assert.match(out.source, /rejected/);
});

test("the HTTP path: health, page, quote, pay", async () => {
  await new Promise<void>((r) => server.listen(0, r));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const post = (p: string, b: object) => fetch(base + p, { method: "POST", headers: { "x-visitor": "visitor-1234" }, body: JSON.stringify(b) });
  try {
    assert.equal((await fetch(base + "/health")).status, 200);
    assert.equal((await fetch(base + "/", { method: "HEAD" })).status, 200);
    assert.match(await (await fetch(base + "/")).text(), /capital de giro/i);
    assert.equal(((await (await fetch(base + "/api/businesses")).json()) as unknown[]).length, BUSINESSES.length);
    assert.equal((await post("/api/pay", { business: "padaria", code, days: 10, key: "key-00000009" })).status, 200);
    assert.equal((await post("/api/pay", { business: "padaria", code, days: 9, key: "key-00000009" })).status, 409);
  } finally {
    server.close();
  }
});
