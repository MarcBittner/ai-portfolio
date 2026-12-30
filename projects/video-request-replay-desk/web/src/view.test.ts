import { expect, test } from "vitest";
import { chance, score } from "./view";

const row = { key: "all", name: "All", live: 1, candidate: 2, verdict: "" };

test("counts passing checks and words the chance", () => {
  expect(score([{ key: "a", name: "A", passed: true, detail: "" }, { key: "b", name: "B", passed: false, detail: "" }])).toBe("1 of 2 checks pass");
  expect(chance({ ...row, fixed: 0, broke: 0, p: 1 })).toBe("nothing changed");
  expect(chance({ ...row, fixed: 20, broke: 0, p: 0 })).toBe("chance under 0.1%");
  expect(chance({ ...row, fixed: 3, broke: 0, p: 0.25 })).toBe("chance 25.0%");
});
