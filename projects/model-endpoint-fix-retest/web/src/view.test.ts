import { expect, test } from "vitest";
import { customers, headline, percent, whole } from "./view";

test("customer calls are whole numbers or refused", () => {
  expect(customers("12, 40;85\n160")).toEqual([12, 40, 85, 160]);
  for (const bad of ["", "12, x", "0", "1.5", "-3"]) expect(customers(bad)).toBeNull();
});

test("limits are whole and within reach", () => {
  expect(whole("30", 365)).toBe(30);
  for (const bad of ["", "0", "366", "2.5", "x"]) expect(whole(bad, 365)).toBeNull();
});

test("a script that gets no answer is not shown as zero percent", () => {
  expect(percent(null)).toBe("nothing");
  expect(percent(0.99833)).toBe("99.8%");
  expect(percent(1)).toBe("100%");
});

test("the headline never says closed while something is unsettled", () => {
  expect(headline("open", "closed")).toBe("One finding stays open");
  expect(headline("unclear", "closed")).toContain("not all can be closed");
  expect(headline("closed", "closed")).toBe("Both findings can be closed");
});
