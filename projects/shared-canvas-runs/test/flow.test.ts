import assert from "node:assert/strict";
import { test } from "node:test";
import { AssetStore, runFlow, type NodeRun } from "../src/server/engine.ts";
import { mockProvider, type Provider } from "../src/server/models.ts";
import { Room } from "../src/server/room.ts";
import { appRouter } from "../src/server/router.ts";
import { Rooms } from "../src/server/room.ts";
import { connectError } from "../src/shared/graph.ts";
import { Rejected, applyOp, starterGraph } from "../src/shared/ops.ts";

const instant: Provider = async (c) => (c.kind === "video" || c.kind === "mix" ? "data:image/svg+xml;utf8,%3Csvg%3E%3C%2Fsvg%3E" : `${c.kind}:${c.text}`);

test("an edit re-runs only what depends on it", async () => {
  const store = new AssetStore();
  let g = starterGraph();
  const first = await runFlow(g, store, instant, () => {});
  assert.deepEqual([first.made, first.reused, first.spent], [6, 0, 89]);
  g = applyOp(g, { type: "edit", id: "audio", baseVersion: 1, text: "drums" });
  const seen: Record<string, NodeRun> = {};
  const second = await runFlow(g, store, instant, (id, r) => (seen[id] = r));
  assert.deepEqual([second.made, second.reused, second.spent, second.saved], [2, 4, 20, 69]);
  assert.equal(seen.video.status, "cached");
  assert.equal(seen.mix.status, "done");
});

test("independent branches run at the same time", async () => {
  let live = 0;
  let peak = 0;
  const slow: Provider = async (c) => {
    peak = Math.max(peak, ++live);
    await new Promise((r) => setTimeout(r, 10));
    live--;
    return instant(c);
  };
  await runFlow(starterGraph(), new AssetStore(), slow, () => {});
  assert.equal(peak, 2);
});

test("a timeout is retried once, and a hard failure skips only what is downstream", async () => {
  const seen: Record<string, NodeRun> = {};
  const g = applyOp(starterGraph(), { type: "edit", id: "video", baseVersion: 1, text: "fail" });
  const totals = await runFlow(g, new AssetStore(), mockProvider, (id, r) => (seen[id] = r));
  assert.equal(seen.audio.status, "done");
  assert.equal(seen.audio.attempts, 2);
  assert.equal(seen.video.status, "failed");
  assert.equal(seen.mix.status, "skipped");
  assert.equal(totals.failed, 1);
  assert.equal(totals.spent, 24);
});

test("a stale edit is rejected and the first edit stands", async () => {
  const room = new Room(instant);
  room.apply({ type: "edit", id: "brief", baseVersion: 1, text: "theirs" }, "Ana");
  assert.throws(() => room.apply({ type: "edit", id: "brief", baseVersion: 1, text: "mine" }, "Ben"), Rejected);
  assert.equal(room.graph.nodes[0].text, "theirs");
  const api = appRouter.createCaller({ rooms: new Rooms() });
  await api.edit({ room: "abcdef", who: "a", op: { type: "edit", id: "brief", baseVersion: 1, text: "x" } });
  await assert.rejects(api.edit({ room: "abcdef", who: "b", op: { type: "edit", id: "brief", baseVersion: 1, text: "y" } }), { code: "CONFLICT" });
});

test("loops and wrong media types cannot be wired", () => {
  const g = starterGraph();
  assert.match(connectError(g, "audio", "image")!, /cannot take audio/);
  const two = applyOp(applyOp(g, { type: "add", id: "p2", kind: "prompt", x: 0, y: 0 }), { type: "connect", source: "prompt", target: "p2" });
  assert.match(connectError(two, "p2", "prompt")!, /loop/);
});

test("results are marked out of date after an upstream edit", async () => {
  const room = new Room(instant);
  await room.run("Ana");
  room.apply({ type: "edit", id: "prompt", baseVersion: 1, text: "warmer" }, "Ana");
  const s = room.snapshot();
  assert.equal(s.runs.brief.stale, false);
  assert.equal(s.runs.mix.stale, true);
});
