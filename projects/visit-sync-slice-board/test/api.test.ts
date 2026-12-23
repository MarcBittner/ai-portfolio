import { after, before, test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { init, pool, reset } from "../src/db.ts";
import { server } from "../src/http.ts";
import { measure, project, sampleEvents, sampleSlices } from "../src/rules.ts";

let base = "";
before(async () => {
  await init();
  await reset();
  await new Promise<void>((r) => server.listen(0, r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(async () => {
  server.close();
  await pool.end();
});

const post = async (slice: string, body: unknown) => {
  const res = await fetch(`${base}/api/slices/${slice}`, { method: "POST", body: JSON.stringify(body) });
  return { status: res.status, data: await res.json() };
};
const slice = (data: any, id: string) => data.slices.find((s: any) => s.id === id);

test("a repeated site message changes nothing", () => {
  const events = sampleEvents();
  const slices = sampleSlices();
  assert.deepEqual(project([...events, ...events], slices), project(events, slices));
});

test("arrival order leaves wrong days that version order fixes", () => {
  const events = sampleEvents();
  const slices = sampleSlices();
  slices[1].scope = "all";
  assert.ok(measure(events, slices, "changes") > 2);
  slices[1].ordering = "version";
  assert.equal(measure(events, slices, "changes"), 0);
});

test("pilot, change, roll out, keep", async () => {
  assert.equal((await post("changes", { type: "release", scope: "pilot" })).data.error, "not_done");
  await post("changes", { type: "check", index: 2, checked: true });
  const pilot = await post("changes", { type: "release", scope: "pilot" });
  assert.equal(slice(pilot.data, "changes").met, false);
  assert.equal((await post("changes", { type: "target", target: 50 })).data.error, "target_locked");
  assert.equal((await post("changes", { type: "release", scope: "all" })).data.error, "target_missed");
  const fixed = await post("changes", { type: "order_by_version" });
  assert.equal(slice(fixed.data, "changes").met, true);
  assert.equal((await post("changes", { type: "release", scope: "all" })).status, 200);
  const kept = await post("changes", { type: "decide", decision: "keep", reason: "No stale days at any site." });
  assert.equal(slice(kept.data, "changes").decision, "keep");
  assert.match(kept.data.decisions[0], /keep/);
});

test("the window warning ships after the slice it depends on", async () => {
  await reset();
  await post("window", { type: "check", index: 0, checked: true });
  await post("window", { type: "check", index: 1, checked: true });
  assert.equal((await post("window", { type: "release", scope: "pilot" })).data.error, "needs_earlier_slice");
});

test("discovery can end in stop, with a reason", async () => {
  assert.equal((await post("writeback", { type: "decide", decision: "stop", reason: " " })).data.error, "reason_required");
  const res = await post("writeback", { type: "decide", decision: "stop", reason: "One site of four would allow writes." });
  assert.match(res.data.update, /Stopped/);
});

test("bad input is refused", async () => {
  assert.equal((await post("changes", null)).status, 400);
  assert.equal((await post("nothing", { type: "release" })).data.error, "unknown_slice");
});
