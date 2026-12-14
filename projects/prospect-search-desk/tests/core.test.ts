import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp } from "../src/app.ts";
import { generateContacts } from "../src/data.ts";
import { loadTest } from "../src/load.ts";
import { matchProfile } from "../src/match.ts";
import { rulesToFilter } from "../src/ask.ts";
import { Index } from "../src/search.ts";
import { validateFilter } from "../src/validate.ts";

delete process.env.LLM_GATEWAY_URL;
const idx = new Index(generateContacts(20_000));

test("data is reproducible", () => assert.deepEqual(generateContacts(500), generateContacts(500)));

test("search agrees with a brute-force scan", () => {
  const filter = { text: "sales director", state: ["NY" as const, "CA" as const], email: ["valid" as const] };
  const r = idx.search({ filter, limit: 100 });
  const want = idx.contacts.filter((c) => /sales/i.test(c.title + c.company + c.name) && /director/i.test(c.title + c.company + c.name) && ["NY", "CA"].includes(c.state) && c.email === "valid");
  assert.equal(r.total, want.length);
  assert.ok(r.total > 0);
});

test("an unknown word returns nothing, and paging is stable", () => {
  assert.equal(idx.search({ filter: { text: "zzzz" } }).total, 0);
  const a = idx.search({ filter: { seniority: ["vp"] }, limit: 5, offset: 0 });
  const b = idx.search({ filter: { seniority: ["vp"] }, limit: 5, offset: 5 });
  assert.notEqual(a.rows[0]!.id, b.rows[0]!.id);
  assert.equal(a.total, b.total);
});

test("the rule parser maps words to schema-valid filters", () => {
  const f = rulesToFilter("VPs of sales at fintech companies in New York with a verified email");
  assert.deepEqual(f.seniority, ["vp"]);
  assert.deepEqual(f.industry, ["fintech"]);
  assert.deepEqual(f.state, ["NY"]);
  assert.deepEqual(f.email, ["valid"]);
  assert.equal(f.text, "sales");
  assert.equal(validateFilter(f).ok, true);
  assert.equal(rulesToFilter("verified in the last 2 weeks").verifiedWithinDays, 14);
});

test("the schema rejects unknown fields and out-of-range values", () => {
  assert.equal(validateFilter({ role: "x" }).ok, false);
  assert.equal(validateFilter({ state: ["ZZ"] }).ok, false);
  assert.equal(validateFilter({ verifiedWithinDays: 9999 }).ok, false);
});

test("profile match: exact, near, and none", () => {
  const c = idx.contacts.find((x) => x.email === "valid" && x.verifiedDaysAgo <= 90)!;
  const exact = matchProfile(idx, c.name, c.company);
  assert.ok(exact.contact && exact.confidence >= 0.7);
  assert.equal(matchProfile(idx, "Zed Nobody", "Nowhere Inc").contact, null);
  const near = matchProfile(idx, `${c.name.split(" ")[0]} Unknownsurname`, c.company);
  assert.ok(near.confidence <= 0.4);
});

test("concurrent load reports ordered percentiles", async () => {
  const r = await loadTest(idx, 50, 5);
  assert.equal(r.requests, 250);
  assert.ok(r.p50 <= r.p95 && r.p95 <= r.p99);
});

test("API: health, bad filter, ask falls back to rules and says so", async () => {
  const server = createApp("/nonexistent").listen(0);
  const base = `http://127.0.0.1:${(server.address() as any).port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const bad = await fetch(`${base}/api/search`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ filter: { nope: 1 } }) });
    assert.equal(bad.status, 400);
    const ok = await (await fetch(`${base}/api/ask`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ q: "directors in texas" }) })).json();
    assert.equal(ok.by, "rules");
    assert.ok(ok.result.total > 0);
  } finally {
    server.close();
  }
});
