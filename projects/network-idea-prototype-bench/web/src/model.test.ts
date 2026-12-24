import { expect, test } from "vitest";
import { show } from "./model";

test("booleans read as words", () => {
  expect([show(true), show(false), show(2.5)]).toEqual(["yes", "no", "2.5"]);
});
