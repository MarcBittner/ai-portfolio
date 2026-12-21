import assert from "node:assert/strict";
import test from "node:test";
import { LADDER, chooseRung, estimate, initialState, run, stepPlayer } from "../src/player";

test("estimate is pulled down by the worst recent sample", () => {
  assert.equal(estimate([]), 0);
  assert.equal(estimate([6000, 6000, 6000, 100]), 150);
  assert.equal(estimate([1000, 1000]), 1000);
});

test("chooseRung drops straight to what the connection can carry", () => {
  assert.equal(chooseRung([900, 900, 900, 900], 20, 3), 0);
  assert.equal(chooseRung([7000, 7000, 7000, 7000], 20, 3), 3);
});

test("chooseRung climbs one rung at a time and only with a healthy buffer", () => {
  const fast = [9000, 9000, 9000, 9000];
  assert.equal(chooseRung(fast, 5, 0), 0);
  assert.equal(chooseRung(fast, 12, 0), 1);
});

test("a low buffer never allows holding or raising quality", () => {
  assert.equal(chooseRung([9000, 9000, 9000, 9000], 2, 2), 1);
  assert.equal(chooseRung([9000, 9000, 9000, 9000], 2, 0), 0);
});

test("good network: reaches a high rung with no stalls", () => {
  const s = run("good", 90);
  assert.equal(s.stalls, 0);
  assert.ok(s.rung >= 2);
});

test("congested network: stays low and never stalls", () => {
  let s = initialState();
  for (let i = 0; i < 120; i++) {
    s = run("congested", 1, s);
    if (i > 10) assert.ok(s.rung <= 1, `rung ${s.rung} at ${i}`);
  }
  assert.equal(s.stalls, 0);
});

test("offline: buffers once, resumes after reconnect", () => {
  const off = run("offline", 10);
  assert.equal(off.stalled, true);
  assert.equal(off.stalls, 1);
  assert.equal(run("good", 3, off).stalled, false);
});

test("flaky network: steps down on the dip", () => {
  const s = run("flaky", 18);
  assert.ok(LADDER[s.rung]!.kbps <= 800);
});

test("manual quality is respected even when it stalls", () => {
  const s = run("congested", 30, { ...initialState(), auto: false, manual: 3 });
  assert.equal(s.rung, 3);
  assert.ok(s.stalls > 0);
});

test("paused playback keeps filling the buffer and never stalls", () => {
  const s = run("good", 5, { ...initialState(), playing: false });
  assert.equal(s.stalled, false);
  assert.ok(s.buffer > 6);
});

test("buffer is capped", () => {
  assert.equal(run("good", 200, { ...initialState(), playing: false }).buffer, 30);
});
