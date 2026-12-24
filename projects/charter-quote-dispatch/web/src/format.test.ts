import { test } from "node:test";
import assert from "node:assert/strict";
import { fromInput, money, progress, toInput, zulu } from "./format.ts";

test("times stay in UTC both ways", () => {
  const clock = "2030-03-04T14:00:00.000Z";
  assert.equal(toInput(clock, 2), "2030-03-04T16:00");
  assert.equal(fromInput("2030-03-04T16:00"), "2030-03-04T16:00:00Z");
  assert.equal(zulu(clock), "Mar 4 14:00Z");
});

test("money and progress", () => {
  assert.equal(money(-1200), "−$1,200");
  assert.equal(progress("2030-03-04T15:00:00Z", "2030-03-04T14:00:00Z", "2030-03-04T16:00:00Z"), 0.5);
  assert.equal(progress("2030-03-04T12:00:00Z", "2030-03-04T14:00:00Z", "2030-03-04T16:00:00Z"), 0);
});
