import { expect, test } from "vitest";
import { clock } from "./format";

test("pipeline durations read as minutes", () => {
  expect(clock(0)).toBe("0 s");
  expect(clock(60)).toBe("1 min");
  expect(clock(1425)).toBe("23 min 45 s");
});
