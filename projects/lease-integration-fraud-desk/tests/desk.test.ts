import { test } from "node:test";
import assert from "node:assert/strict";
import { feedHealth, ingest, openDb, queue, deadLetters } from "../src/db.js";
import { BATCH } from "../src/scenario.js";
import { capacity, checkManifests, loadManifests } from "../src/platform.js";
import { validNote } from "../src/note.js";
import { parseFeed } from "../src/feeds.js";

async function run() {
  const db = await openDb();
  const results = [];
  for (const d of BATCH) results.push(await ingest(db, d.source, d.raw));
  return { db, results };
}

test("the batch lands: 6 accepted, 1 duplicate, 1 dead letter", async () => {
  const { results } = await run();
  const n = (o: string) => results.filter((r) => r.outcome === o).length;
  assert.deepEqual([n("accepted"), n("duplicate"), n("dead_letter")], [6, 1, 1]);
});

test("redelivery changes nothing: the unique key is the idempotency guard", async () => {
  const { db } = await run();
  const before = (await queue(db)).length;
  for (const d of BATCH.slice(0, 6)) assert.equal((await ingest(db, d.source, d.raw)).outcome, "duplicate");
  assert.equal((await queue(db)).length, before);
});

test("a reused file is caught across feeds, in SQL, and the first applicant is not flagged", async () => {
  const { db } = await run();
  const q = (await queue(db)) as any[];
  const hale = q.find((r) => r.externalId === "B-2002");
  const ruiz = q.find((r) => r.externalId === "A-1001");
  assert.ok(hale.flags.some((f: any) => f.rule === "reused-document"));
  assert.equal(ruiz.verdict, "clear");
});

test("doctored stub scores hold with arithmetic and editor evidence", async () => {
  const { db } = await run();
  const cole = ((await queue(db)) as any[]).find((r) => r.externalId === "A-1002");
  assert.equal(cole.verdict, "hold");
  assert.deepEqual(cole.flags.map((f: any) => f.rule).sort(), ["arithmetic", "editor-metadata", "income-mismatch"]);
});

test("schema drift is kept with its raw payload and the reason names the field", async () => {
  const { db } = await run();
  const dead = (await deadLetters(db)) as any[];
  assert.equal(dead.length, 1);
  assert.match(dead[0].reason, /Person\.Mail/);
  assert.match(dead[0].raw, /Ines Duarte/);
});

test("feed health adds up per feed", async () => {
  const { db } = await run();
  const h = await feedHealth(db);
  assert.deepEqual(h.map((x) => x.delivered), [3, 3, 2]);
  assert.equal(h.find((x) => x.source === "feed-b")!.dead, 1);
});

test("all three feeds normalise to the same shape", () => {
  const [a, b, c] = [BATCH[0], BATCH[2], BATCH[4]].map((d) => parseFeed(d.source, d.raw));
  assert.deepEqual(Object.keys(a).sort(), Object.keys(b).sort());
  assert.deepEqual(Object.keys(b).sort(), Object.keys(c).sort());
  assert.equal(b.monthlyIncome, 5500);
  assert.equal(b.unit, "12C");
});

test("manifests pass every platform check, and a missing probe is caught", () => {
  const docs = loadManifests("k8s/platform.yaml");
  assert.ok(checkManifests(docs).every((c) => c.ok), JSON.stringify(checkManifests(docs).filter((c) => !c.ok)));
  const bad = structuredClone(docs);
  delete bad[0].spec.template.spec.containers[0].readinessProbe;
  assert.equal(checkManifests(bad).find((c) => c.rule.startsWith("readiness"))!.ok, false);
});

test("capacity clamps to the autoscaler bounds and says when it saturates", () => {
  const docs = loadManifests("k8s/platform.yaml");
  assert.equal(capacity(docs, 10).pods, 3);
  assert.equal(capacity(docs, 100).pods, 4);
  const hot = capacity(docs, 1000);
  assert.equal(hot.pods, 12);
  assert.equal(hot.saturated, true);
});

test("a model note that invents a number or decides is rejected", () => {
  const flags = [{ rule: "arithmetic", weight: 50, evidence: "paystub shows gross 6100 minus deductions 1200, which is 4900, but net says 6900" }];
  assert.equal(validNote("Cole's stub shows net 6900 where gross 6100 minus 1200 gives 4900.", "Cole Mercer", flags), true);
  assert.equal(validNote("Cole's stub is off by 2500, check it.", "Cole Mercer", flags), false);
  assert.equal(validNote("Cole's stub does not add up, so deny the application.", "Cole Mercer", flags), false);
});
