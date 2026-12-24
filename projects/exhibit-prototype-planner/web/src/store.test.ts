import { expect, it } from "vitest";
import { sampleProject } from "./sample";
import { restore } from "./store";

it("brings a saved project back, results included", () => {
  const p = sampleProject();
  p.parts[0] = { ...p.parts[0], settled: "fails", notBefore: p.today + 9, spent: 5_000, tally: { inside: 3, total: 9 }, lastResult: "3 of 9" };
  p.parts[1] = { ...p.parts[1], lock: "both" };
  expect(restore(JSON.stringify(p))).toEqual(p);
});

it("refuses a saved project that is broken instead of failing on it", () => {
  const p = sampleProject();
  for (const text of [null, "", "{", "null", "{}", JSON.stringify({ ...p, parts: [{}] }), JSON.stringify({ ...p, today: null })]) {
    expect(restore(text)).toBeNull();
  }
  const endless = sampleProject();
  endless.parts[0].drawn.lead = 1e12;
  expect(restore(JSON.stringify(endless))).toBeNull();
});
