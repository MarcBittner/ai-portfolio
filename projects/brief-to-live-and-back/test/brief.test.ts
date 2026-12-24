import { expect, test } from "vitest";
import { fee, feesLost, openQuestions, readBrief, SAMPLES, settle } from "../src/shared/brief";

const today = new Date("2026-12-24T12:00:00Z");
const DECK = SAMPLES[0]!.text;

test("each sentence of the brief gets a job", () => {
  const f = readBrief(DECK, today);
  expect(f.lines.map((l) => [l.text, l.uses])).toEqual([
    ["A card deck for hard conversations.", ["page"]],
    ["60 questions for couples who stopped asking.", ["page"]],
    ["$38, and the first 500 get a signed box.", ["price", "bonus"]],
    ["Ships in March.", ["ship"]],
    ["Get their phone numbers too.", ["phone"]],
    ["I want it up tonight, before the episode goes out.", ["note"]],
  ]);
});

test("facts come out of the founder's words", () => {
  const f = readBrief(DECK, today);
  expect(f).toMatchObject({
    name: "A card deck for hard conversations", price: 3800, sign: "$", units: null,
    bonus: { count: 500, what: "a signed box" }, ship: "2027-03", wantsPhone: true, points: ["60 questions for couples who stopped asking."],
  });
});

test("what the brief leaves open has to be answered, and only that", () => {
  const f = readBrief(DECK, today);
  expect(openQuestions(f, {})).toEqual(["units", "charge", "phone"]);
  expect(openQuestions(f, { units: 2000, charge: "ship", phone: "no" })).toEqual([]);
  const full = readBrief("Tea towel. £12. We can make 300. Ships in 3 weeks.", today);
  expect(full).toMatchObject({ price: 1200, sign: "£", units: 300, ship: "2027-01" });
  expect(openQuestions(full, {})).toEqual(["charge"]);
});

test("no price makes it a waiting list with nothing to charge", () => {
  const f = readBrief("An app that asks you one question a night. Launching this summer.", today);
  expect(f.price).toBeNull();
  expect(openQuestions(f, {})).toEqual([]);
  expect(settle(f, {}).charge).toBe("none");
});

test.each([
  ["$1,250 each", 125000], ["$9.50", 950], ["40 dollars", 4000], ["free", null], ["€0", null], ["$99999999", null],
])("price in %s", (text, price) => expect(readBrief(`A thing. ${text}.`, today).price).toBe(price));

test("a month already gone means next year, this month means this year", () => {
  expect(readBrief("X. Ships in November.", today).ship).toBe("2027-11");
  expect(readBrief("X. Ships in December.", today).ship).toBe("2026-12");
  expect(readBrief("X. Delivered in May 2028.", today).ship).toBe("2028-05");
});

test("a number that is part of the product is not the stock", () => {
  expect(readBrief("A box of 24 candles. $20. Only 24 candles in a box.", today).units).toBeNull();
  expect(readBrief("A lamp. $20. Only 24.", today).units).toBe(24);
});

test("an empty or endless brief does not break the page", () => {
  expect(readBrief("", today).name).toBe("");
  const f = readBrief("word ".repeat(900), today);
  expect(f.name.length).toBeLessThanOrEqual(80);
  expect(readBrief(Array.from({ length: 60 }, (_, i) => `Point ${i}.`).join(" "), today).points).toHaveLength(4);
});

test("card fees by hand: 2.9% of $38.00 is $1.102, plus 30 cents, rounded", () => {
  expect(fee(3800)).toBe(140);
  expect(feesLost(3800, 41, "now")).toBe(5740);
  expect(feesLost(3800, 41, "ship")).toBe(0);
});

test("the brief's own stock wins over an answer given for an earlier brief", () => {
  const f = readBrief("A print. $65. Only 240. Ships in May.", today);
  expect(settle(f, { units: 2000 }).units).toBe(240);
});

test("a shipping month that has passed is asked about, not printed", () => {
  const f = readBrief("A print. $65. Only 240. Ships in May 2020.", today);
  expect(f.ship).toBeNull();
  expect(openQuestions(f, {})).toContain("ship");
});
