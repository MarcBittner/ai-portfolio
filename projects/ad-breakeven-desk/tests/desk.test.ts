import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/app.ts";
import { check } from "../src/check.ts";
import { DEFAULT_OFFER, economics } from "../src/offer.ts";
import { judge, runDay, wilson } from "../src/test.ts";
import { firstBatch, nextBatch, repair } from "../src/write.ts";

test("breakeven is first order margin plus expected upsell margin", () => {
  const e = economics(DEFAULT_OFFER);
  assert.equal(e.front, 23.71);
  assert.equal(e.breakevenCpa, 28.27);
});

test("checker blocks overreaching copy and passes the sheet's own facts", () => {
  const rules = check("Cures insomnia in 7 days", "Doctor approved. 70% off today.").map((p) => p.rule);
  for (const r of ["Health claim", "Unproven authority", "Number not on file", "Wrong discount"]) assert.ok(rules.includes(r), r);
  assert.deepEqual(check("Try it for 60 days", "200 mg of magnesium, 0 g added sugar."), []);
});

test("every clean draft passes, risky drafts are blocked, and a rewrite clears them", () => {
  const ads = firstBatch();
  assert.equal(ads.filter((a) => a.problems.length).length, 2);
  const taken = ads.map((a) => a.headline);
  for (const a of ads.filter((x) => x.problems.length)) assert.deepEqual(repair(a, taken).problems, []);
});

test("a call is only made when the whole range sits on one side of breakeven", () => {
  const base = { id: "A1", days: 1 };
  assert.equal(judge({ ...base, spend: 120, clicks: 100, orders: 4 }, DEFAULT_OFFER).call, "Keep testing");
  assert.equal(judge({ ...base, spend: 600, clicks: 550, orders: 45 }, DEFAULT_OFFER).call, "Scale");
  assert.equal(judge({ ...base, spend: 600, clicks: 550, orders: 3 }, DEFAULT_OFFER).call, "Stop");
  const [low, high] = wilson(0, 0);
  assert.deepEqual([low, high], [0, 1]);
});

test("next batch comes from winning angles, is new copy and passes the check", () => {
  const ads = firstBatch();
  const fresh = nextBatch(ads, ["offer", "offer", "guarantee"]);
  assert.equal(fresh.length, 2);
  for (const a of fresh) {
    assert.deepEqual(a.problems, []);
    assert.ok(!ads.some((b) => b.headline === a.headline));
  }
});

test("a simulated day is repeatable", () => {
  const [ad] = firstBatch();
  assert.deepEqual(runDay(ad, undefined), runDay(ad, undefined));
});

const app = createApp(".");
let url = "";
before(async () => {
  await new Promise<void>((r) => app.listen(0, r));
  url = `http://127.0.0.1:${(app.address() as AddressInfo).port}`;
});
after(() => { app.close(); });

const post = (path: string, body: unknown) => fetch(url + path, { method: "POST", body: JSON.stringify(body) });

test("five days over the API: blocked ads never spend, stopped ads stop, a winner appears", async () => {
  const { ads, offer } = await (await fetch(url + "/api/start")).json();
  let results: { id: string; spend: number }[] = [];
  let verdicts: Record<string, { call: string }> = {};
  for (let i = 0; i < 5; i++) ({ results, verdicts } = await (await post("/api/day", { ads, offer, results })).json());
  assert.equal(results.length, 5);
  const calls = Object.values(verdicts).map((v) => v.call);
  assert.ok(calls.includes("Scale"), calls.join());
  assert.ok(calls.includes("Stop"), calls.join());
  const stopped = results.find((r) => verdicts[r.id].call === "Stop")!;
  const after = await (await post("/api/day", { ads, offer, results })).json();
  assert.equal(after.results.find((r: { id: string }) => r.id === stopped.id).spend, stopped.spend);
  const next = await (await post("/api/next", { ads, offer, results })).json();
  assert.ok(next.added >= 1);
});

test("bad input is refused and health answers", async () => {
  assert.equal((await post("/api/day", { ads: "x" })).status, 422);
  assert.equal((await post("/api/day", { ads: [{ id: "A", headline: "h", text: "t", angle: "toString" }] })).status, 422);
  assert.equal((await fetch(url + "/health")).status, 200);
});
