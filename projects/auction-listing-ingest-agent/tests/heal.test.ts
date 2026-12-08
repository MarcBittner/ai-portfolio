import assert from "node:assert/strict";
import { test } from "node:test";
import { BASELINE_MAPPING, baselineRecords } from "../src/data";
import { Ask, heal } from "../src/heal";
import { ambiguousNewLots, compose, dropPrice, nestPrice, renameOpaque, renameReadable, unitKm } from "../src/mutate";
import { Pipeline } from "../src/pipeline";

const others = (feed: "auction-house-a" | "dealer-b" | "venue-c") => new Pipeline().others(feed);

test("an unchanged feed produces no field changes", async () => {
  const p = await heal({ records: baselineRecords("dealer-b"), current: BASELINE_MAPPING["dealer-b"], others: others("dealer-b") });
  assert.equal(p.status, "ready");
  assert.deepEqual(p.fields.filter((f) => f.evidence !== "retained"), []);
});

test("readable renames are healed by name and value shape", async () => {
  const c = renameReadable("dealer-b", baselineRecords("dealer-b"), BASELINE_MAPPING["dealer-b"]);
  const p = await heal({ records: c.recs, current: BASELINE_MAPPING["dealer-b"], others: others("dealer-b") });
  assert.equal(p.status, "ready");
  assert.equal(p.mapping.price?.path, "list_price");
  assert.equal(p.mapping.chassis_id?.path, "frame_no");
});

test("a silent unit change is caught by comparing with other feeds", async () => {
  const c = compose(renameReadable, unitKm)("dealer-b", baselineRecords("dealer-b"), BASELINE_MAPPING["dealer-b"]);
  const p = await heal({ records: c.recs, current: BASELINE_MAPPING["dealer-b"], others: others("dealer-b") });
  assert.equal(p.mapping.mileage?.path, "odometer");
  assert.equal(p.mapping.mileage?.transform, "km_to_mi");
  assert.equal(p.fields.find((f) => f.target === "mileage")?.evidence, "cross-feed");
});

test("opaque numeric columns are told apart by cross-feed agreement", async () => {
  const c = renameOpaque("venue-c", baselineRecords("venue-c"), BASELINE_MAPPING["venue-c"]);
  const p = await heal({ records: c.recs, current: BASELINE_MAPPING["venue-c"], others: others("venue-c") });
  assert.deepEqual(p.mapping.price, { path: "f2", transform: "gbp_to_usd" });
  assert.deepEqual(p.mapping.mileage, { path: "f3", transform: "identity" });
});

test("nested price in a foreign currency gets the right transform", async () => {
  const c = nestPrice("venue-c", baselineRecords("venue-c"), BASELINE_MAPPING["venue-c"]);
  const p = await heal({ records: c.recs, current: BASELINE_MAPPING["venue-c"], others: others("venue-c") });
  assert.deepEqual(p.mapping.price, { path: "sale.amount", transform: "gbp_to_usd" });
});

test("a removed price makes the healer abstain instead of guessing", async () => {
  const c = dropPrice("dealer-b", baselineRecords("dealer-b"), BASELINE_MAPPING["dealer-b"]);
  const p = await heal({ records: c.recs, current: BASELINE_MAPPING["dealer-b"], others: others("dealer-b") });
  assert.equal(p.status, "abstain");
  assert.ok(p.reasons.some((r) => r.includes("price")));
});

test("ambiguous columns without overlap abstain offline", async () => {
  const a = ambiguousNewLots();
  const p = await heal({ records: a.recs, current: BASELINE_MAPPING["venue-c"], others: others("venue-c") });
  assert.equal(p.status, "abstain");
  assert.equal(p.model.asked, false);
});

test("model answer is accepted only when it names a candidate field", async () => {
  const a = ambiguousNewLots();
  const prompts: string[] = [];
  const ask: Ask = async (_s, u) => { prompts.push(u); return { text: "`result`", tier: "fallback", label: "small model" }; };
  const p = await heal({ records: a.recs, current: BASELINE_MAPPING["venue-c"], others: others("venue-c"), ask });
  assert.equal(p.mapping.price?.path, "result");
  assert.equal(p.status, "needs_review");
  assert.equal(p.fields.find((f) => f.target === "price")?.evidence, "model");
  assert.equal(p.model.tier, "fallback");
  assert.equal(prompts.length, 1);
  assert.ok(prompts[0].includes("reserve") && prompts[0].includes("result"));

  const bad: Ask = async () => ({ text: "ghost", tier: "fallback", label: "" });
  const q = await heal({ records: a.recs, current: BASELINE_MAPPING["venue-c"], others: others("venue-c"), ask: bad });
  assert.equal(q.status, "abstain");
  assert.ok(q.model.rejected[0].includes("not one of the candidate fields"));
});

test("a model that fails leaves the proposal abstained and says why", async () => {
  const a = ambiguousNewLots();
  const ask: Ask = async () => { throw new Error("gateway answered 503"); };
  const p = await heal({ records: a.recs, current: BASELINE_MAPPING["venue-c"], others: others("venue-c"), ask });
  assert.equal(p.status, "abstain");
  assert.equal(p.model.error, "gateway answered 503");
});

test("model is not asked when code already resolved everything", async () => {
  let calls = 0;
  const ask: Ask = async () => { calls++; return { text: "x", tier: "free", label: "" }; };
  const c = renameReadable("dealer-b", baselineRecords("dealer-b"), BASELINE_MAPPING["dealer-b"]);
  const p = await heal({ records: c.recs, current: BASELINE_MAPPING["dealer-b"], others: others("dealer-b"), ask });
  assert.equal(calls, 0);
  assert.equal(p.model.asked, false);
});

test("pipeline: break, propose, approve, catalog recovers; abstained proposals cannot be applied", async () => {
  const pl = new Pipeline();
  const before = pl.catalog().length;
  const { scenarios } = await import("../src/scenarios");
  const sc = scenarios().find((s) => s.id === "a-nested-price")!;
  const rep = pl.ingest(sc.feed, sc.text);
  assert.equal(rep.verdict, "broken");
  assert.equal(pl.catalog().length, before, "last good data stays published");
  const prop = await pl.heal(sc.feed);
  assert.equal(prop.status, "ready");
  const out = pl.decide(prop.id, true);
  assert.equal(out.report?.verdict, "ok");
  assert.equal(pl.catalog().length, before);
  assert.equal(pl.feeds.get(sc.feed)!.version, 2);

  const np = scenarios().find((s) => s.id === "b-no-price")!;
  pl.ingest(np.feed, np.text);
  const ap = await pl.heal(np.feed);
  assert.throws(() => pl.decide(ap.id, true), /abstained/);
});
