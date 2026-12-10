import assert from "node:assert/strict";
import { test } from "node:test";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/app";
import { CATALOG } from "../src/catalog";
import { evaluate } from "../src/eval";
import { suggest } from "../src/model";
import { MAX_ATTEMPTS, Workflow } from "../src/orders";
import { nightlyFeed, runNightly } from "../src/pricejob";
import { matchList, packsFor, SAMPLE } from "../src/roomlist";
import { SearchIndex } from "../src/search";

const catalog = () => new Map(CATALOG.map((p) => [p.sku, p]));
const drafted = () => {
  const c = catalog();
  const flow = new Workflow();
  flow.draft(matchList(SAMPLE, new SearchIndex(CATALOG)), c, "t");
  return { c, flow };
};
const by = (flow: Workflow, supplier: string) => flow.orders.find((o) => o.supplier === supplier)!;

test("labelled set passes with no wrong product", () => {
  const r = evaluate();
  assert.deepEqual(r.failures, []);
  assert.equal(r.wrongSku, 0);
});

test("tile gets cut waste and whole boxes", () => {
  assert.deepEqual(packsFor(catalog().get("NG-FT-101")!, 85), { packs: 7, orderedQty: 108.5 });
});

test("a lost reply is retried under the same key without a duplicate order", () => {
  const { flow } = drafted();
  flow.submitAll();
  flow.tick();
  flow.tick();
  const harbor = by(flow, "harbor");
  assert.equal(harbor.state, "confirmed");
  assert.equal(harbor.attempts, 3);
  assert.equal(flow.api.acceptedCount, 2);
});

test("a supplier that stays down ends in dead letter and can be replayed", () => {
  const { flow } = drafted();
  flow.submitAll();
  for (let i = 0; i < MAX_ATTEMPTS - 1; i++) flow.tick();
  const alder = by(flow, "alder");
  assert.equal(alder.state, "dead letter");
  assert.equal(alder.attempts, MAX_ATTEMPTS);
  assert.equal(flow.replay(alder.id), true);
  assert.equal(alder.state, "confirmed");
});

test("nightly job quarantines bad rows, holds a dearer draft order, and applies once", () => {
  const { c, flow } = drafted();
  const done = new Set<string>();
  const first = runNightly("d1", nightlyFeed(c), c, done, flow);
  assert.equal(first.quarantined.length, 3);
  assert.equal(by(flow, "northgate").state, "needs re-approval");
  flow.submitAll();
  assert.equal(by(flow, "northgate").attempts, 0);
  const price = c.get("NG-CT-401")!.priceCents;
  assert.equal(runNightly("d1", nightlyFeed(c), c, done, flow).skipped, true);
  assert.equal(c.get("NG-CT-401")!.priceCents, price);
});

test("model answers outside the shortlist are discarded", async () => {
  const options = [catalog().get("AO-LT-801")!, catalog().get("AO-LT-802")!];
  const say = (text: string) => async () => ({ text, tier: "free", label: "" });
  assert.equal((await suggest("Kitchen", "pendants", options, say("B."), "v")).sku, "AO-LT-802");
  assert.equal((await suggest("Kitchen", "pendants", options, say("E"), "v")).accepted, false);
  assert.equal((await suggest("Kitchen", "pendants", options, say("Both look good"), "v")).accepted, false);
  assert.equal((await suggest("Kitchen", "pendants", options, async () => { throw new Error("down"); }, "v")).accepted, false);
});

test("the API runs a list through to confirmed orders", async () => {
  const server = createApp(undefined, () => {}).listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const post = async (path: string, body: object) => {
    const r = await fetch(base + path, { method: "POST", headers: { "content-type": "application/json", "x-session": "t" }, body: JSON.stringify(body) });
    return { status: r.status, body: (await r.json()) as any };
  };
  try {
    assert.equal((await post("/api/orders", {})).status, 400);
    const m = await post("/api/match", { list: SAMPLE });
    const pendant = m.body.lines.find((l: any) => l.text.includes("pendant"));
    assert.equal(pendant.status, "review");
    assert.equal((await post("/api/choose", { line: pendant.n, sku: "NG-FT-101" })).status, 400);
    assert.equal((await post("/api/choose", { line: pendant.n, sku: pendant.candidates[0] })).status, 200);
    assert.equal((await post("/api/orders", {})).body.orders.length, 3);
    const sent = await post("/api/submit", {});
    assert.ok(sent.body.orders.some((o: any) => o.state === "confirmed"));
    assert.equal((await post("/api/replay", { order: "PO-99" })).status, 409);
    assert.equal((await fetch(base + "/health")).status, 200);
  } finally {
    server.close();
  }
});
