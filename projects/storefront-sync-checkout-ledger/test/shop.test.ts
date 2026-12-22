import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { after, before, beforeEach, test } from "node:test";
import { app, state } from "../src/app";
import { editBrandStores, syncCatalog } from "../src/catalog";
import { CartLine, checkout, reconcile, refund } from "../src/checkout";
import { migrate, pool } from "../src/db";
import { seed } from "../src/seed";

before(() => migrate());
beforeEach(() => seed());
after(() => pool.end());

const line = (sku: string, qty: number, unit_cents: number): CartLine => ({ sku, qty, unit_cents });
const pay = (lines: CartLine[], over: Partial<{ key: string; useCredit: boolean; network: "ok" | "lost_reply" | "declined" }> = {}) =>
  checkout({ key: randomUUID(), useCredit: false, network: "ok", ...over, lines });
const stock = async (sku: string) => (await pool.query("SELECT stock FROM variants WHERE sku=$1", [sku])).rows[0].stock;
const mugs = [line("MUG-SPECK", 2, 2200)];

async function balanced() {
  const { check } = await state();
  assert.equal(check.all_accounts_cents, 0);
  assert.equal(check.provider_cents, check.ledger_cents);
}

test("a sale splits between credit and card, pays the brand and earns reward", async () => {
  const r = await pay(mugs, { useCredit: true });
  assert.equal(r.status, "paid");
  const s = await state();
  assert.deepEqual([s.orders[0].credit_cents, s.orders[0].card_cents, s.credit_cents], [1000, 3400, 220]);
  assert.equal(s.accounts.find((a) => a.id === "brand:cedar")?.balance_cents, 4400);
  assert.equal(await stock("MUG-SPECK"), 7);
  await balanced();
});

test("the same payment key, even sent at once, makes one order and one charge", async () => {
  const key = randomUUID();
  const [a, b] = await Promise.all([pay(mugs, { key }), pay(mugs, { key })]);
  assert.equal(a.orderId, b.orderId);
  assert.equal((await pool.query("SELECT count(*)::int AS n FROM orders")).rows[0].n, 1);
  assert.equal((await pool.query("SELECT count(*)::int AS n FROM processor_charges")).rows[0].n, 1);
  await assert.rejects(pay([line("MUG-SPECK", 1, 2200)], { key }), /different cart/);
});

test("two shoppers cannot both take the last unit", async () => {
  const results = await Promise.allSettled([pay([line("TOTE-OLIVE", 1, 3400)]), pay([line("TOTE-OLIVE", 1, 3400)])]);
  assert.deepEqual(results.map((r) => r.status).sort(), ["fulfilled", "rejected"]);
  assert.equal(await stock("TOTE-OLIVE"), 0);
});

test("a lost reply stays unknown until reconciliation finds the charge", async () => {
  const r = await pay(mugs, { network: "lost_reply" });
  assert.equal(r.status, "unknown");
  let s = await state();
  assert.notEqual(s.check.provider_cents, s.check.ledger_cents);
  assert.match(await reconcile(), /marked paid/);
  s = await state();
  assert.equal(s.orders[0].status, "paid");
  await balanced();
  assert.match(await reconcile(), /Nothing to reconcile/);
});

test("reconciliation releases stock and credit when the provider has no charge", async () => {
  const r = await pay(mugs, { useCredit: true, network: "lost_reply" });
  await pool.query("DELETE FROM processor_charges");
  assert.match(await reconcile(), /no charge, cancelled/);
  assert.equal((await state()).credit_cents, 1000);
  assert.equal(await stock("MUG-SPECK"), 9);
  assert.equal(r.status, "unknown");
  await balanced();
});

test("a declined card charges nothing and gives the stock and credit back", async () => {
  assert.equal((await pay(mugs, { useCredit: true, network: "declined" })).status, "declined");
  assert.equal(await stock("MUG-SPECK"), 9);
  assert.equal((await state()).credit_cents, 1000);
  await balanced();
});

test("part refunds return exactly what was paid, once each", async () => {
  const r = await pay(mugs, { useCredit: true });
  const lineId = (await state()).orders[0].lines[0].id;
  const key = randomUUID();
  await refund(r.orderId, lineId, key);
  assert.match(await refund(r.orderId, lineId, key), /already made/);
  await refund(r.orderId, lineId, randomUUID());
  await assert.rejects(refund(r.orderId, lineId, randomUUID()), /Nothing left/);
  const s = await state();
  assert.equal(s.credit_cents, 1000);
  assert.equal(s.check.provider_cents, 0);
  assert.equal(s.accounts.find((a) => a.id === "brand:cedar")?.balance_cents, 0);
  await balanced();
});

test("reward credit already spent comes off the refund instead of going negative", async () => {
  const first = await pay(mugs);
  await pay([line("CNDL-FIG", 1, 1850)], { useCredit: true });
  const lineId = (await state()).orders.find((o) => o.id === first.orderId)!.lines[0].id;
  const before = (await state()).credit_cents;
  await refund(first.orderId, lineId, randomUUID());
  await refund(first.orderId, lineId, randomUUID());
  const s = await state();
  assert.ok(s.credit_cents >= 0 && s.credit_cents <= before);
  await balanced();
});

test("the database refuses an unbalanced or edited ledger entry", async () => {
  const c = await pool.connect();
  try {
    await c.query("BEGIN");
    await c.query("INSERT INTO ledger_txns (kind) VALUES ('bad')");
    await c.query("INSERT INTO ledger_postings (txn_id, account_id, amount_cents) SELECT max(id), 'card', 5 FROM ledger_txns");
    await assert.rejects(c.query("COMMIT"), /does not balance/);
    await assert.rejects(c.query("UPDATE ledger_postings SET amount_cents = 1"), /append-only/);
  } finally {
    c.release();
  }
});

test("sync applies changes, ignores a late update and refuses a bad row", async () => {
  await editBrandStores();
  assert.match(await syncCatalog(), /3 updated, 1 added, 1 late one ignored, 1 bad one refused/);
  const s = await state();
  const by = (sku: string) => s.variants.find((v) => v.sku === sku)!;
  assert.equal(by("TOTE-SAND").price_cents, 3800);
  assert.equal(by("CNDL-CEDAR").stock, 0);
  assert.equal(by("MUG-SPECK").photo, "mug-blue");
  assert.equal(by("BEANIE-MOSS").stock, 8);
  assert.equal(by("CNDL-FIG").price_cents, 1850);
  await assert.rejects(pay([line("TOTE-SAND", 1, 3400)]), /price of Canvas tote \(Sand\) changed/);
  await editBrandStores();
  assert.match(await syncCatalog(), /4 updated, 0 added, 1 late one ignored, 1 bad one refused/);
});

test("sync does not resell units held by an unfinished order", async () => {
  await pay([line("CNDL-FIG", 2, 1850)], { network: "lost_reply" });
  await pool.query(
    "INSERT INTO brand_updates (brand_id,sku,product,option_label,price_cents,stock,photo,revision) VALUES ('cedar','CNDL-FIG','Soy candle','Fig',1850,7,'candle-fig',2)",
  );
  await syncCatalog();
  assert.equal(await stock("CNDL-FIG"), 5);
});

test("the HTTP API serves state and refuses a bad cart", async () => {
  const server = app().listen(0);
  const url = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  try {
    assert.equal((await fetch(`${url}/health`)).status, 200);
    assert.equal((await (await fetch(`${url}/api/state`)).json() as { variants: unknown[] }).variants.length, 6);
    const bad = await fetch(`${url}/api/checkout`, { method: "POST", body: JSON.stringify({ key: randomUUID(), lines: [] }) });
    assert.equal(bad.status, 400);
    assert.equal((await fetch(`${url}/photos/mug-blue.svg`)).status, 200);
    assert.equal((await fetch(`${url}/../package.json`)).status, 404);
  } finally {
    server.close();
  }
});
