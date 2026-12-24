import { expect, test } from "vitest";
import type { Change } from "./api";
import { group, ready, split, summary } from "./view";

const c = (verdict: Change["verdict"], state: Change["state"] = "proposed") => ({ verdict, state }) as Change;

test("only allowed or approved changes are ready to save", () => {
  expect(ready(c("alone"))).toBe(true);
  expect(ready(c("ask"))).toBe(false);
  expect(ready(c("ask", "approved"))).toBe(true);
  expect(ready(c("refused"))).toBe(false);
  expect(ready(c("alone", "saved"))).toBe(false);
  expect(ready(c("alone", "conflict"))).toBe(false);
});

test("the summary counts what is left", () => {
  expect(summary([c("alone"), c("alone"), c("ask"), c("ask", "approved")])).toBe("The agent may save 2 alone, you approved 1, 1 waits for you.");
  expect(summary([c("alone", "unknown"), c("refused")])).toBe("1 change is stuck, 1 was refused.");
  expect(summary([c("ask", "saved")])).toBe("Everything from this call is dealt with.");
  expect(group(c("ask", "conflict"))).toBe("stuck");
});

test("a quote is found in its line whatever the capitals", () => {
  expect(split("Good. We sign.", "we sign.")).toEqual(["Good. ", "We sign.", ""]);
  expect(split("Good.", "bad")).toEqual(["Good.", "", ""]);
});
