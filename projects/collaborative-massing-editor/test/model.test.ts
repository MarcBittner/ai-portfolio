import { test } from "node:test";
import assert from "node:assert/strict";
import { apply, diff, emptyDoc, fingerprint, live, makeOp, restoreOps, seedOps, validOp, type Doc, type Op } from "../src/doc.js";
import { bruteClashes, campus, gridClashes, type Pair } from "../src/spatial.js";
import { metrics } from "../src/metrics.js";

const seeded = (): Doc => { const d = emptyDoc(); seedOps().forEach((o) => apply(d, o)); return d; };

test("concurrent edits to one field converge in either order and are reported on both sides", () => {
  const a = seeded(), b = seeded();
  const x = makeOp(a, "Ana", "Tower A", "floors", 16);
  const y = makeOp(b, "Ben", "Tower A", "floors", 9);
  apply(a, x); apply(b, y);
  assert.notEqual(fingerprint(a), fingerprint(b));
  const onA = apply(a, y), onB = apply(b, x);
  assert.equal(fingerprint(a), fingerprint(b));
  assert.equal(onA?.kept.v, 9);
  assert.equal(onA?.lost.v, 16);
  assert.deepEqual(onA?.kept, onB?.kept);
});

test("edits to different fields both survive with no conflict", () => {
  const a = seeded(), b = seeded();
  const x = makeOp(a, "Ana", "Tower A", "floors", 16);
  const y = makeOp(b, "Ben", "Tower A", "use", "retail");
  apply(a, x); apply(b, y);
  assert.equal(apply(a, y), null);
  assert.equal(apply(b, x), null);
  const t = live(a).find((v) => v.id === "Tower A")!;
  assert.deepEqual([t.floors, t.use], [16, "retail"]);
});

test("a later edit that saw the earlier one is not a conflict, and replaying is harmless", () => {
  const a = seeded(), b = seeded();
  const x = makeOp(a, "Ana", "Loft", "floors", 7);
  apply(a, x); apply(b, x);
  const y = makeOp(b, "Ben", "Loft", "floors", 8);
  apply(b, y);
  assert.equal(apply(a, y), null);
  assert.equal(apply(a, x), null);
  assert.equal(fingerprint(a), fingerprint(b));
});

test("any delivery order gives the same model", () => {
  const src = seeded();
  const ops: Op[] = [];
  for (let i = 0; i < 40; i++) {
    const op = makeOp(src, i % 2 ? "Ana" : "Ben", ["Tower A", "Loft"][i % 3 % 2], "floors", 1 + (i % 20));
    apply(src, op); ops.push(op);
  }
  const d = emptyDoc();
  [...seedOps(), ...ops].reverse().forEach((o) => apply(d, o));
  assert.equal(fingerprint(d), fingerprint(src));
});

test("restoring a version puts the model back through ordinary edits", () => {
  const d = seeded();
  const before = live(d);
  apply(d, makeOp(d, "Ana", "Tower B", "deleted", true));
  apply(d, makeOp(d, "Ana", "Tower A", "floors", 20));
  assert.deepEqual(diff(before, live(d)).map((c) => `${c.id} ${c.kind}`).sort(), ["Tower A changed", "Tower B removed"]);
  const ops = restoreOps(d, "Ana", before);
  assert.equal(ops.length, 2);
  assert.deepEqual(live(d), before);
});

test("the grid finds exactly the clashes brute force finds", () => {
  const key = (p: Pair[]) => p.map((x) => [...x].sort().join()).sort();
  for (const seed of [1, 7, 99]) {
    const boxes = campus(600, seed).map((b) => ({ ...b, pos: { x: b.pos.x - 400, y: b.pos.y - 400 } }));
    const grid = key(gridClashes(boxes));
    assert.ok(grid.length > 0);
    assert.deepEqual(grid, key(bruteClashes(boxes)));
  }
});

test("the opening scheme is clean and a tall tower is flagged", () => {
  const d = seeded();
  const m = metrics(live(d));
  assert.deepEqual([m.clashes, m.tooTall, m.offSite], [[], [], []]);
  apply(d, makeOp(d, "Ana", "Tower A", "floors", 16));
  assert.deepEqual(metrics(live(d)).tooTall, ["Tower A"]);
});

test("bad operations are rejected", () => {
  const good = seedOps()[2];
  assert.ok(validOp(good));
  assert.ok(!validOp({ ...good, v: 1e9 }));
  assert.ok(!validOp({ ...good, key: "__proto__" }));
  assert.ok(!validOp({ ...good, s: { t: -1, by: "x" } }));
});
