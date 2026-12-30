import test from "node:test";
import assert from "node:assert/strict";
import { SAMPLES, hooks, storyboard, checks, fixTiming, total, shotAt, handoff } from "../web/cut.mjs";

const brief = SAMPLES[0];
const board = () => storyboard(brief, hooks(brief)[0]);

test("a launch message becomes a storyboard of the asked length with a prompt per shot", () => {
  for (const sample of SAMPLES) for (const seconds of [10, 15, 30]) {
    const b = storyboard({ ...sample, seconds }, hooks(sample)[1]);
    assert.ok(Math.abs(total(b) - seconds) < 0.05, `${total(b)} for ${seconds}`);
    for (const s of b.shots) {
      assert.ok(s.imagePrompt.includes(sample.product) || s.imagePrompt.includes(s.visual));
      assert.ok(s.videoPrompt.includes("9:16"));
    }
  }
});

test("five different hooks, each usable", () => {
  const all = hooks(brief);
  assert.equal(new Set(all.map((h) => h.line)).size, 5);
});

test("the checks name a late reader, a long shot and a cut off the beat", () => {
  const b = board();
  b.shots[1].caption = "one two three four five six seven eight nine ten eleven twelve";
  b.shots[1].seconds = 1.5;
  b.shots[2].seconds = 6.13;
  const bad = checks(b).filter((c) => !c.ok).map((c) => c.id);
  for (const id of ["reading", "drag", "beat"]) assert.ok(bad.includes(id), id);
});

test("fix timing puts every cut on the beat and gives captions time to be read", () => {
  const b = board();
  b.shots[1].caption = "one two three four five six seven eight nine";
  b.shots[1].seconds = 0.7;
  const fixed = fixTiming(b);
  const failed = checks(fixed).filter((c) => !c.ok && ["reading", "beat", "drag", "length"].includes(c.id));
  assert.deepEqual(failed, []);
  assert.equal(b.shots[1].seconds, 0.7);
});

test("the playhead finds its shot and the handoff lists every shot", () => {
  const b = board();
  assert.equal(shotAt(b, 0).index, 0);
  assert.equal(shotAt(b, b.shots[0].seconds + 0.01).index, 1);
  assert.equal(shotAt(b, 999).index, b.shots.length - 1);
  const sheet = handoff(b);
  assert.equal(sheet.match(/^## Shot /gm).length, b.shots.length);
  assert.ok(sheet.includes(b.shots.at(-1).caption));
});
