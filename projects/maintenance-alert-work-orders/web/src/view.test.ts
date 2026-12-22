import { expect, test } from "vitest";
import { changes, line } from "./view";

test("scales a series into the box, low values at the bottom", () => {
  expect(line([1, 2, 3], 100, 10)).toBe("M0.0,10.0L50.0,5.0L100.0,0.0");
  expect(line([5, 5], 10, 10)).toBe("M0.0,10.0L10.0,10.0");
});

test("writes change against baseline", () => {
  expect(changes([0.69, 6.99, -0.001])).toEqual(["+69%", "+7 °C", "0%"]);
});
