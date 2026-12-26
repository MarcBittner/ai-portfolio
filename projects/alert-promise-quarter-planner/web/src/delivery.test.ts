import { expect, test } from "vitest";
import { type Load, type Platform, cause, effective, reachedAfter, run } from "./delivery";

/** One channel and round numbers, so that each time can be worked out by hand. */
const plain: Platform = {
  lookup: 100, sms: 200, push: 1000, voice: 1000, smsShare: 1, pushShare: 0, voiceShare: 0,
  lane: 0, second: 0, watch: 0, secondRate: 100, spare: 0, manualSwitch: 900, watchSwitch: 45, zoneShare: 0.5,
};
const quiet: Load = { people: 10_000, routine: 0, smsDown: false, zoneLost: false };

test("the slowest step sets the pace", () => {
  // lookup 100 a second: 90% of 10,000 people after 90 s, although texts could go twice as fast
  expect(reachedAfter(plain, quiet, 0.9)).toBe(90);
  // now texts are slower than the lookup: 9,000 / 50 = 180 s
  expect(reachedAfter({ ...plain, sms: 50 }, quiet, 0.9)).toBe(180);
});

test("a faster step that is not the slowest changes nothing", () => {
  expect(reachedAfter({ ...plain, sms: 2000 }, quiet, 0.9)).toBe(90);
});

test("an alert waits behind the newsletter unless it has its own lane", () => {
  const noon = { ...quiet, routine: 60_000 };
  expect(reachedAfter(plain, noon, 0.9)).toBe(690); // 60,000 / 100 = 600 s, then 90 s
  expect(reachedAfter({ ...plain, lane: 1 }, noon, 0.9)).toBe(90);
});

test("when the text provider is down, a second one helps only as fast as somebody switches", () => {
  const down = { ...quiet, smsDown: true };
  expect(reachedAfter(plain, down, 0.9)).toBeNull();
  // looked up by then, so 9,000 texts at 100 a second after the switch
  expect(reachedAfter({ ...plain, second: 1 }, down, 0.9)).toBe(990);
  expect(reachedAfter({ ...plain, second: 1, watch: 1 }, down, 0.9)).toBe(135);
  expect(reachedAfter({ ...plain, watch: 1 }, down, 0.9)).toBeNull(); // nothing to switch to
});

test("losing a zone halves every step, spare workers prevent it", () => {
  const zone = { ...quiet, zoneLost: true };
  expect(reachedAfter(plain, zone, 0.9)).toBe(180);
  expect(reachedAfter({ ...plain, spare: 1 }, zone, 0.9)).toBe(90);
});

test("a person counts once, by the first channel that arrives", () => {
  // half take texts, half take calls, independent of each other: 1 - 0.5 * 0.5 = 75% can be reached at all
  const two = { ...plain, smsShare: 0.5, voiceShare: 0.5 };
  expect(run(two, quiet).at(-1)).toBeCloseTo(0.75, 6);
  expect(reachedAfter(two, quiet, 0.9)).toBeNull();
});

test("the reached share never falls and never passes what is possible", () => {
  const p = { ...plain, smsShare: 0.9, pushShare: 0.4, voiceShare: 0.2 };
  const c = run(p, { people: 20_000, routine: 5_000, smsDown: true, zoneLost: true });
  c.forEach((v, i) => { if (i) expect(v).toBeGreaterThanOrEqual(c[i - 1]); expect(v).toBeLessThanOrEqual(1); });
});

test("work changes the platform only through its stated effect", () => {
  expect(effective(plain, [{ lookup: 800 }, { lane: 1 }])).toMatchObject({ lookup: 800, lane: 1, sms: 200 });
  expect(effective(plain, [{ lookup: 50 }]).lookup).toBe(100); // work never makes a step slower
});

test("the cause is the trouble of the day when the promise holds without it, else our own slowest step", () => {
  expect(cause(plain, { ...quiet, routine: 60_000 }, 0.9, 120)).toEqual({ step: "routine", after: 90 });
  expect(cause(plain, { ...quiet, smsDown: true }, 0.9, 120)).toEqual({ step: "outage", after: 90 });
  // without the trouble the day is still too slow for a promise of 60, but the trouble costs most of the time: it is named
  expect(cause(plain, { ...quiet, routine: 60_000 }, 0.9, 60)).toEqual({ step: "routine", after: 90 });
  expect(cause(plain, { ...quiet, smsDown: true }, 0.9, 60)).toEqual({ step: "outage", after: 90 });
  // on a quiet day 90 s are too long for a promise of 60: the lookup is to blame, 9,000 / 200 = 45 s without it
  expect(cause(plain, quiet, 0.9, 60)).toEqual({ step: "lookup", after: 45 });
});
