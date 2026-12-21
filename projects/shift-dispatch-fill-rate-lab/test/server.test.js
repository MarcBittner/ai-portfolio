import test from "node:test";
import assert from "node:assert/strict";
import { createApp } from "../src/app.js";

async function withServer(fn) {
  const srv = createApp();
  await new Promise((r) => srv.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${srv.address().port}`;
  try { await fn(base); } finally { srv.close(); }
}
const post = (base, p, b) => fetch(base + p, { method: "POST", body: JSON.stringify(b) }).then(async (r) => [r.status, await r.json()]);

test("health and page", () => withServer(async (b) => {
  assert.equal((await fetch(b + "/health")).status, 200);
  assert.match(await (await fetch(b + "/")).text(), /Shift dispatch fill-rate lab/);
}));

test("a passing experiment can be promoted and becomes the live config", () => withServer(async (b) => {
  const [, exp] = await post(b, "/api/experiments", { seed: 7 });
  assert.equal(exp.review.ready, true);
  const [code] = await post(b, "/api/promote", { id: exp._id });
  assert.equal(code, 200);
  const st = await (await fetch(b + "/api/state")).json();
  assert.equal(st.production.by, exp._id);
  assert.equal(st.decisions[0].decision, "promoted");
}));

test("a failing experiment is rejected and the rejection is logged", () => withServer(async (b) => {
  const [, exp] = await post(b, "/api/experiments", { seed: 7, offerCap: 12, waveSize: 8, waves: 5 });
  const [code, out] = await post(b, "/api/promote", { id: exp._id });
  assert.equal(code, 409);
  assert.ok(out.failed.length > 0);
  const st = await (await fetch(b + "/api/state")).json();
  assert.equal(st.decisions[0].decision, "rejected");
  assert.equal(st.production.by, "initial");
}));

test("out-of-range inputs are clamped, bad JSON is a 400", () => withServer(async (b) => {
  const [, exp] = await post(b, "/api/experiments", { waveSize: 999, offerCap: -4 });
  assert.equal(exp.config.waveSize, 10);
  assert.equal(exp.config.offerCap, 1);
  const r = await fetch(b + "/api/experiments", { method: "POST", body: "{" });
  assert.equal(r.status, 400);
}));
