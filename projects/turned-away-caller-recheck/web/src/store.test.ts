import { expect, test } from "vitest";
import { fresh, marks, parse, span, weekday } from "./store";

test("a damaged browser entry still opens the page", () => {
  for (const raw of [null, "", "{", "[]", "3", '{"asOf":"soon","perDay":"x","answers":[1]}', '{"perDay":0,"prep":999}'])
    expect(parse(raw)).toEqual(fresh());
  expect(parse('{"perDay":2,"decisions":{"T-01":"keep"}}')).toMatchObject({ perDay: 2, decisions: { "T-01": "keep" } });
});

test("dates read the way people say them", () => {
  expect(span("2023-03-01", "2023-03-24")).toBe("March 1 to 24, 2023");
  expect(span("2023-03-01", "2023-03-01")).toBe("March 1, 2023");
  expect(span("2025-12-28", "2026-01-02")).toBe("December 28, 2025 to January 2, 2026");
  expect(weekday("2026-12-28")).toBe("Mon, Dec 28");
});

test("only the quoted words are marked", () => {
  expect(marks("No, I never called.", ["i never called"])).toEqual([
    { text: "No, ", on: false }, { text: "I never called", on: true }, { text: ".", on: false }]);
  expect(marks("This is Dana.", ["This is [name]."])).toEqual([{ text: "This is Dana.", on: true }]);
  expect(marks("Hello", [])).toEqual([{ text: "Hello", on: false }]);
});
