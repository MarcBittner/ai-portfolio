import { expect, it } from "vitest";
import { makePlan } from "./engine/plan";
import { extras, fingerprint, pack, sampleState, unpack } from "./state";

it("comes back after a reload with the same stores, limits and releases", () => {
  const s = sampleState();
  s.week = "peak";
  s.log.peak["Harbor Street"] = ["one more reader"];
  s.start.peak["Harbor Street"] = { hours: 412, readers: 1, pay: 0 };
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

it("charges a store for the hours, readers and change pay that repairs put in, and never credits hours taken out by hand", () => {
  const { stores, std } = sampleState();
  const harbor = stores.normal[1]; // 412 h at $26, one reader
  const more = { ...harbor, readers: 2, shifts: [...harbor.shifts, { day: 0, start: 14, end: 22, people: 1 }] };
  const was = { [harbor.name]: { hours: 412, readers: 1, pay: 27 } };
  expect(extras([more], was, std)).toEqual({ [harbor.name]: { hours: 4, cost: 4 * 26 + 35 + 27 } });
  expect(extras([{ ...harbor, shifts: harbor.shifts.slice(1) }], was, std)[harbor.name].hours).toBe(0);
  expect(extras([more], {}, std)).toEqual({});
});
