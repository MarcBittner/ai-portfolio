import { describe, expect, test } from "bun:test";
import { checkLine, checkQuestion, checkSay } from "../src/proof/lines.ts";

const crates = "There are 6 crates with 7 parts in each.";
const cards = "24 cards are shared equally between 6 children.";

/** The sum fits the numbers of the story, but the question asks for something else. A guess here would reach a child. */
const ASKS_FOR_SOMETHING_ELSE: [string, string][] = [
  [`${crates} How many crates are there?`, "6 × 7"],
  ["There are 6 crates. Each crate holds 7 parts. How many crates are there?", "6 × 7"],
  ["3 friends each have 5 pens. How many friends are there?", "3 × 5"],
  [`${cards} How many children are there?`, "24 ÷ 6"],
  [`${cards} How many cards are there?`, "24 ÷ 6"],
  ["There are 24 eggs. They are packed into boxes of 6. How many eggs are there?", "24 ÷ 6"],
  ["There are 24 eggs. Each box holds 6 eggs. How many boxes are there?", "24 × 6"],
  ["There are 5 red balls and 7 blue balls. How many red balls are there?", "5 + 7"],
  ["There are 14 cats and 9 dogs. How many cats are there now?", "14 + 9"],
  ["A girl has 12 apples. She buys 5 pears. How many apples does she have?", "12 + 5"],
  [`${crates} Then 8 screws arrive. How many parts are there now?`, "6 × 7 + 8"],
  ["Tom has 8 marbles. Ana has 5 marbles. How many marbles does Tom have?", "8 + 5"],
  ["Tom has 8 marbles and Ana has 5 marbles. How many marbles does she have?", "8 + 5"],
  ["A pen costs $3 and a book costs $5. How much does the book cost?", "$3 + $5"],
  ["There are 30 children. 1/3 of them are girls. How many are boys?", "1/3 × 30"],
  ["There are 30 children. 1/3 of them are girls. How many children are there?", "1/3 × 30"],
  ["A ticket costs $7. How much do 6 tickets cost?", "$7 + $6"],
  ["A ticket costs $7. How much do 6 tickets cost?", "7 + 6"],
  ["A bag weighs 3 kg. How much do 4 bags weigh?", "3 + 4"],
  ["A ticket costs $7. How much do 6 drinks cost?", "6 × $7"],
];

const STILL_RIGHT: [string, string][] = [
  [`${crates} How many parts are there?`, "6 × 7"],
  [`${crates} Then 8 more parts arrive. How many parts are there now?`, "6 × 7 + 8"],
  ["There are 34 apples in the red bucket and 28 in the blue bucket. How many apples are there altogether?", "34 + 28"],
  ["There are 5 red balls and 7 blue balls. How many balls are there altogether?", "5 + 7"],
  ["There are 14 cats and 9 dogs. How many animals are there in total?", "14 + 9"],
  ["Tom has 8 marbles and Ana has 5 marbles. How many marbles do they have altogether?", "8 + 5"],
  ["A shop has 8 red cars and 5 blue cars. How many cars does the shop have?", "8 + 5"],
  ["A girl has 12 apples. She buys 5 more. How many apples does the girl have now?", "12 + 5"],
  ["There are 24 eggs. They are packed into boxes of 6. How many boxes are needed?", "24 ÷ 6"],
  [`${cards} How many cards does each child get?`, "24 ÷ 6"],
  ["There are 24 moon rocks. 2/3 of them are red. How many moon rocks are red?", "2/3 × 24"],
  ["A pen costs $3 and a book costs $5. How much do they cost altogether?", "$3 + $5"],
  ["A ticket costs $7. How much do 6 tickets cost?", "6 × $7"],
  ["A bag weighs 3 kg. How much do 4 bags weigh?", "4 × 3 kg"],
  ["A spider has 8 legs. How many legs do 5 spiders have?", "5 × 8"],
  ["Each box holds 12 eggs. How many eggs are there in 3 boxes?", "3 × 12"],
];

describe("a story that asks for something the sum does not give", () => {
  for (const [q, c] of ASKS_FOR_SOMETHING_ELSE) test(q, () => { expect(["not_checked", "wrong"]).toContain(checkQuestion(q, c, 5).verdict); });
  for (const [q, c] of STILL_RIGHT) test(`still right: ${q}`, () => { expect(checkQuestion(q, c, 5)).toEqual({ verdict: "right" }); });
});

describe("two ways to write a number", () => {
  test("a space between thousands", () => {
    expect(checkLine("10 000 + 1 = 10 001", 6).verdict).toBe("right");
    expect(checkLine("10 000 + 1 = 11 000", 6)).toMatchObject({ verdict: "wrong", reason: "10 000 + 1 is 10,001, not 11 000." });
    expect(checkSay("Ten, one hundred, one thousand.", "10 100 1000", 6).verdict).not.toBe("wrong");
    expect(checkLine("1 100/200 = 1 1/2", 6).reason ?? "").not.toContain("1100");
  });
  test("taking away a number below zero", () => {
    expect(checkLine("−3 − −5 = 2", 6).verdict).toBe("right");
    expect(checkLine("−3 − −5 = −8", 6).verdict).toBe("wrong");
  });
  test("1e9 is not a number of a lesson", () => {
    expect(checkLine("1e9 + 1 = 2", 6).verdict).toBe("not_checked");
  });
});
