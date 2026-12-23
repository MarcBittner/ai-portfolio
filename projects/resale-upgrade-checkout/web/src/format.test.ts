import { expect, test } from "vitest";
import { tone, usd } from "./format";

test("formats cents", () => expect(usd(12605)).toBe("$126.05"));

test("colours order states", () => {
  expect(tone("confirmed")).toBe("good");
  expect(tone("pending")).toBe("wait");
  expect(tone("declined")).toBe("bad");
});
