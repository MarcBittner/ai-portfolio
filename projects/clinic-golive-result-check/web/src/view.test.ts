import { expect, test } from "vitest";
import { visible, type Row } from "./view";

test("the short list keeps only rows with a problem", () => {
  const rows = [{ problem: "" }, { problem: "held" }] as Row[];
  expect(visible(rows, false)).toHaveLength(1);
  expect(visible(rows, true)).toHaveLength(2);
});
