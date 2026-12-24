import { expect, it } from "vitest";
import { FRESH, restore } from "./keep";

it("brings back a saved desk", () => {
  const desk = { ...FRESH, choices: { ...FRESH.choices, orders: "finish" as const } };
  expect(restore(JSON.stringify(desk))).toEqual(desk);
});

it("starts fresh when the saved desk is missing, broken or from another shape", () => {
  for (const text of [null, "{", "null", "{}", JSON.stringify({ ...FRESH, files: { contracts: "x" } }), JSON.stringify({ ...FRESH, pod: null })])
    expect(restore(text)).toBe(FRESH);
});
