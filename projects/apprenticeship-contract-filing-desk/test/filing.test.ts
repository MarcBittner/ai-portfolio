import "reflect-metadata";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { after, before, test } from "node:test";
import { instalments, parseInput } from "../src/domain";
import { Filing } from "../src/filing";
import { Faults } from "../src/partners";
import { CASES, Review } from "../src/review";
import { Store } from "../src/store";
import { Watch } from "../src/watch";

const store = new Store();
const filing = new Filing(store);
const review = new Review(store, filing);
const watch = new Watch(store);
const raw = { cfaRef: "T-1", apprentice: "A", employer: "E", diploma: "D", funder: "F", amountEuros: 8333.33, startDate: "2026-09-01" };

before(() => store.onModuleInit());
after(() => store.onModuleDestroy());

test("instalments always add up to the total", () => {
  for (const total of [100, 101, 833_333, 9_999_999]) {
    assert.equal(instalments(total).reduce((a, b) => a + b, 0), total);
  }
});

test("bad input is refused with 422", () => {
  assert.throws(() => parseInput({ ...raw, startDate: "soon" }), { http: 422 });
  assert.throws(() => parseInput({ ...raw, amountEuros: -1 }), { http: 422 });
});

for (const c of CASES) {
  test(`version 2 files exactly once: ${c.title}`, async () => {
    const r = await review.one("v2", c.id);
    assert.ok(r.ok, JSON.stringify(r));
  });
}

test("version 1 passes only the case it was written for", async () => {
  const passed = [];
  for (const c of CASES) if ((await review.one("v1", c.id)).ok) passed.push(c.id);
  assert.deepEqual(passed, ["happy"]);
});

test("a changed body under a used key answers 409", async () => {
  const r = await review.one("v2", "changed");
  assert.deepEqual(r.answers, [201, 409]);
});

test("a stopped contract is reported, then resumed to filed", async () => {
  const visitor = randomUUID();
  const out = await filing.intake(visitor, "v2", "key-watch-1", parseInput(raw), new Faults("signature-reply-lost"));
  assert.equal(out.http, 424);
  const kinds = (await watch.check(visitor)).map((a) => a.kind).sort();
  assert.deepEqual(kinds, ["stuck", "unrecorded"]);
  assert.equal((await filing.run(visitor, out.id, new Faults("none"))).http, 201);
  assert.deepEqual(await watch.check(visitor), []);
  assert.equal(await store.envelopes.countDocuments({ visitor }), 1);
  await store.clear(visitor);
});

test("a held lock turns a second worker away", async () => {
  const name = randomUUID();
  const release = await store.lock(name);
  assert.ok(release);
  assert.equal(await store.lock(name), null);
  await release();
  const again = await store.lock(name);
  assert.ok(again);
  await again();
});
