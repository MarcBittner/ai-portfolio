import test from "node:test";
import assert from "node:assert/strict";
import { DEFAULTS, runSync } from "../src/sync.js";
import { bench, place } from "../src/fleet.js";
import { FLEET_PRESETS, SYNC_PRESETS } from "../src/presets.js";
import { decode, encodeDelta, encodeFull, snapSum, toSnap, spawn, stepEnt } from "../src/world.js";

const run = (o: object) => runSync({ ...DEFAULTS, ...o });

test("same seed gives the same run", () => {
  assert.deepEqual(run({}), run({}));
});

test("delta snapshots round-trip to the server checksum and are smaller than full", () => {
  const ents = Array.from({ length: 50 }, (_, i) => spawn(i));
  const a = toSnap(1, 0, ents);
  stepEnt(ents[3], { seq: 1, ax: 1, ay: 0 }, true);
  const b = toSnap(2, 0, ents);
  const d = encodeDelta(a, b);
  assert.ok(d.length < encodeFull(b).length / 10);
  assert.equal(snapSum(decode(d, a)), snapSum(b));
});

test("no snapshot ever decodes to a state the server did not have", () => {
  for (const preset of Object.values(SYNC_PRESETS)) {
    const r = run({ ...preset.params });
    assert.equal(r.stats.desyncs, 0);
    assert.ok(r.stats.snapshotsApplied > 50);
  }
});

test("delta snapshots save bytes over full ones in a default run", () => {
  const r = run({});
  assert.ok(r.stats.bytesSavedPct > 20, String(r.stats.bytesSavedPct));
});

test("server validation rejects speed-hack inputs, a trusting server lets the entity run", () => {
  const safe = run({ ...SYNC_PRESETS.ocean.params });
  const trusting = run({ ...SYNC_PRESETS.trust.params });
  assert.ok(safe.stats.rejectedInputs > 20);
  assert.ok(safe.stats.cheaterDistance < 3);
  assert.equal(trusting.stats.rejectedInputs, 0);
  assert.ok(trusting.stats.cheaterDistance > 20);
});

test("prediction converges to the authoritative position and loss causes corrections", () => {
  const clean = run({ ...SYNC_PRESETS.lan.params });
  const lossy = run({ latencyMs: 120, jitterMs: 30, lossPct: 10, cheater: false });
  assert.ok(clean.stats.converged && lossy.stats.converged);
  assert.equal(clean.stats.corrections, 0);
  assert.ok(lossy.stats.corrections > 0);
});

test("a drop inside the grace window recovers the session, past it starts a new epoch", () => {
  assert.equal(run({ ...SYNC_PRESETS.drop.params }).stats.recovered, true);
  const gone = run({ ...SYNC_PRESETS.expire.params });
  assert.equal(gone.stats.recovered, false);
  assert.equal(gone.stats.epochs, 1);
  assert.ok(gone.stats.converged);
});

test("draining a server moves its rooms with matching state checksums", () => {
  const r = place(FLEET_PRESETS.alpha.spec);
  assert.ok(r.migrations.length > 0);
  assert.ok(r.migrations.every((m) => m.checksumMatch && m.to && m.to !== "use1-a"));
  assert.equal(r.load.find((l) => l.server === "use1-a")!.used, 0);
  assert.deepEqual(r.queued, []);
});

test("a drain with no spare capacity reports the rooms it cannot move", () => {
  const r = place(FLEET_PRESETS.full.spec);
  assert.ok(r.unmigrated.length > 0 || r.queued.length > 0);
});

test("benchmark reports tick cost per entity count", () => {
  const rows = bench([100, 400], 20, 10, 2);
  assert.equal(rows.length, 2);
  assert.ok(rows.every((x) => x.p50Ms >= 0 && x.budgetMs === 50));
});
