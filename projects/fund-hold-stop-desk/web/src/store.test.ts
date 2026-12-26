import { expect, it } from "vitest";
import { load, sampleState, save } from "./store";

it("comes back after a reload as it was left", () => {
  const s = sampleState();
  s.data.teams[0].engineers = 3;
  s.data.settings.horizon = 8;
  s.locks = { "Renewal offers in the customer portal": "promise" };
  expect(load(save(s))).toEqual(s);
});

it("falls back to the sample when the kept text is damaged", () => {
  for (const bad of [null, "", "{", "[]", '{"tables":{}}', save(sampleState()).replace("Platform,5", "Platform,x")]) expect(load(bad)).toBeNull();
  const odd = JSON.parse(save(sampleState()));
  odd.settings.weekCost = -4;
  odd.locks = { Ghost: "promise" };
  expect(load(JSON.stringify(odd))).toEqual(sampleState());
});
