import { expect, it } from "vitest";
import { Board, headline } from "./headline";

const board = (over: Partial<Board>) => ({ pointsAtRisk: 0, pointsOpen: 28, blocked: 0, ...over }) as Board;

it("says what will miss and what is blocked", () => {
  expect(headline(board({ pointsAtRisk: 15, blocked: 2 }))).toBe("15 of 28 open points will miss the sprint. 2 stories are blocked.");
  expect(headline(board({ pointsAtRisk: 3, blocked: 1 }))).toContain("1 story is blocked");
  expect(headline(board({}))).toBe("Everything left in the sprint fits.");
});
