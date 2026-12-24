import { expect, it } from "vitest";
import { makePlan } from "./engine/plan";
import { fingerprint, pack, sampleState, unpack } from "./state";

it("comes back after a reload with the same stores, limits and releases", () => {
  const s = sampleState();
  s.week = "peak";
  s.log.peak["Harbor Street"] = ["one more reader"];
  expect(unpack(pack(s))).toEqual(s);
});

it("falls back to the sample when the saved session is damaged", () => {
  expect(unpack(null)).toBeNull();
  expect(unpack("{")).toBeNull();
  expect(unpack(pack(sampleState()).replace('"minCover":2', '"minCover":"x"'))).toBeNull();
  expect(unpack(pack(sampleState()).replace("07:00,15:30", "07:10,15:30"))).toBeNull();
});

it("notices that a released store no longer matches the plan", () => {
  const { stores, std, ask } = sampleState();
  const small = [stores.normal[2]];
  const row = makePlan(small, std, { ...ask, hours: 5 }).stores[0];
  const print = fingerprint(row, std);
  expect(fingerprint(makePlan(small, std, { ...ask, hours: 5 }).stores[0], std)).toBe(print);
  expect(fingerprint(makePlan(small, std, { ...ask, hours: 6 }).stores[0], std)).not.toBe(print);
  expect(fingerprint(row, { ...std, refillMin: 1 })).not.toBe(print);
});
