import { expect, test } from "vitest";
import { scoreAt } from "./score";

test("a goal counts only once the viewer's video reaches it", () => {
  const plays = [{ at: 20, team: "Hawks" }];
  expect(scoreAt(plays, 19.9).Hawks).toBe(0);
  expect(scoreAt(plays, 20).Hawks).toBe(1);
});
