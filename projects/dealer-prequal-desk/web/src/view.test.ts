import { expect, test } from "vitest";
import { money, newKey, tally } from "./view";

test("money is shown in whole dollars", () => expect(money(4_200_000)).toBe("$42,000"));

test("each request key is new and long enough for the API", () => {
  expect(newKey()).toMatch(/^[A-Za-z0-9-]{8,64}$/);
  expect(newKey()).not.toBe(newKey());
});

test("tally counts only the replies that did the work", () =>
  expect(tally([{ created: true }, { created: false }, {}], "created")).toBe(1));
