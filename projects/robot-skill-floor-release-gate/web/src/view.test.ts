import { expect, test } from "vitest";
import { points, targetY, TOUR } from "./view";

test("the path spans the chart and the target line matches it", () => {
  const out = points([0, 0.8], 0.8).split(" ");
  expect(out[0]).toBe("0.0,120.0");
  expect(out[1]).toBe(`300.0,${targetY([0, 0.8], 0.8).toFixed(1)}`);
});

test("the tour ends on the two rounds of data", () => {
  expect(TOUR.at(-1)!.choice.collected).toEqual(["heavy", "stiff"]);
});
