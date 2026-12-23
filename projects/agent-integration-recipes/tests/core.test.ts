import assert from "node:assert/strict";
import { test } from "node:test";
import { call, ReconnectNeeded, Step } from "../src/connection.js";
import { board, notes } from "../src/insights.js";
import { byKeywords, pick } from "../src/pick.js";
import { ProviderWorld } from "../src/providers.js";
import { RECIPES } from "../src/recipes.js";

const run = async (world: ProviderWorld) => {
  const steps: Step[] = [];
  const waits: number[] = [];
  const result = await call(world, "tracker", "list", { label: "bug" }, (s) => steps.push(s), async (ms) => { waits.push(ms); });
  return { result, kinds: steps.map((s) => s.kind), waits };
};

test("an expired token is refreshed once and the refresh token rotates", async () => {
  const w = new ProviderWorld();
  const old = w.grants.get("tracker")!.refresh;
  w.apply("tracker", { expired: true, rateLimited: false, revoked: false });
  assert.deepEqual((await run(w)).kinds, ["expired", "refreshed", "ok"]);
  assert.throws(() => w.refresh("tracker", old), /already used/);
});

test("a rate limit is waited out for as long as the API asked", async () => {
  const w = new ProviderWorld();
  w.apply("tracker", { expired: true, rateLimited: true, revoked: false });
  const r = await run(w);
  assert.deepEqual(r.kinds, ["expired", "refreshed", "rate_limited", "ok"]);
  assert.deepEqual(r.waits, [250]);
});

test("removed access stops the call and asks for a reconnect", async () => {
  const w = new ProviderWorld();
  w.apply("tracker", { expired: false, rateLimited: false, revoked: true });
  await assert.rejects(run(w), ReconnectNeeded);
});

test("keyword matching and model answers outside the list", async () => {
  assert.equal(byKeywords("tell engineering about new bugs"), "bugs-to-chat");
  assert.equal(byKeywords("order me lunch"), null);
  const p = await pick("brief me on the support ticket", "v", "http://127.0.0.1:1");
  assert.equal(p.recipe, "ticket-brief");
  assert.match(p.by, /keyword/);
});

test("notes follow the numbers", () => {
  assert.equal(board({}).length, RECIPES.length);
  const own = { "renewal-note": { runs: 0, copies: 0, expired: 0, rate_limited: 0, reconnect: 30 } };
  assert.match(notes(own, ["a", "a", "a"])[1], /renewal at risk.*30 times/);
  assert.match(notes(own, ["a", "a", "a"])[3], /"a" \(3 asks\)/);
});
