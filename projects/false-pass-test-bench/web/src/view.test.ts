import { describe, expect, it } from "vitest";
import type { Ran, Row, Workspace } from "./types";
import { freeTestId, headline, idInAddress, nextStep, outOfDate, putTest, requirementProblem } from "./view";

const ws: Workspace = {
  build: "1", requirements: [{ id: "A-1", text: "x" }, { id: "B-2", text: "y" }],
  tests: [{ id: "TC-1", requirement: "A-1", title: "", script: "s" }],
};
const row = (id: string, verdict: Row["verdict"], caught = 0, tried = 0): Row => ({ id, verdict, caught, tried, meaning: "", reason: "" });
const ran: Ran = { ws, result: { build: "1", tests: [{ id: "TC-1", requirement: "A-1", title: "", verdict: "weak", reason: "", evidence: "",
  conforming: [], broken: [], build: { result: "pass", line: null, message: "", asserts: 1, log: [] } }], requirements: [row("A-1", "weak", 1, 5), row("B-2", "no_test", 0, 5)],
  summary: { tests: 1, requirements: 2, passing: 1, good: 0, defects: 0 } } };

describe("a result belongs to one text, script and build", () => {
  it("is current when nothing changed", () => expect(outOfDate(ws, ran, "A-1")).toBe(false));
  it("a new build ends every result", () => {
    expect(outOfDate({ ...ws, build: "2" }, ran, "B-2")).toBe(true);
    expect(headline({ ...ws, build: "2" }, ran).main).toBe("2 requirements have no result for build 2 yet.");
  });
  it("an edited script ends only its own requirement's result", () => {
    const edited = putTest(ws, { ...ws.tests[0], script: "t" });
    expect(outOfDate(edited, ran, "A-1")).toBe(true);
    expect(outOfDate(edited, ran, "B-2")).toBe(false);
  });
  it("an edited text or an added test ends it too", () => {
    expect(outOfDate({ ...ws, requirements: [{ id: "A-1", text: "z" }, ws.requirements[1]] }, ran, "A-1")).toBe(true);
    expect(outOfDate(putTest(ws, { id: "N", requirement: "B-2", title: "", script: "" }), ran, "B-2")).toBe(true);
  });
});

it("the headline sets green tests against evidence", () =>
  expect(headline(ws, ran).main).toBe("1 of 1 tests pass on build 1. Only 0 of 2 requirements have good evidence."));

it("a deleted requirement and its test leave the count", () => {
  const less = { ...ws, requirements: [ws.requirements[1]], tests: [] };
  expect(headline(less, ran).main).toBe("0 of 0 tests pass on build 1. Only 0 of 1 requirements have good evidence.");
  expect(headline(less, ran).sub).not.toContain("A-1");
});

it("an empty list says what to do", () =>
  expect(headline({ ...ws, requirements: [], tests: [] }, null).sub).toContain("Reset sample data"));

it("the weak test that misses most comes first", () => {
  expect(nextStep([row("D", "defect"), row("N", "no_test", 0, 6), row("W1", "weak", 2, 5), row("W2", "weak", 1, 6)])?.id).toBe("W2");
  expect(nextStep([row("G", "good"), row("D", "defect")])?.id).toBe("D");
  expect(nextStep([row("G", "good")])).toBeNull();
});

it("only a requirement id in the address opens a requirement", () => {
  expect(idInAddress("#SYS-201")).toBe("SYS-201");
  expect(idInAddress("")).toBeNull();
  expect(idInAddress("#<b> x")).toBeNull();
});

it("ids", () => {
  expect(requirementProblem(ws, { id: "A-1", text: "x" })).toContain("already");
  expect(requirementProblem(ws, { id: "a b", text: "x" })).toContain("id");
  expect(requirementProblem(ws, { id: "C-3", text: "x" })).toBe("");
  expect(freeTestId(ws, "A-1")).toBe("TC-1-2");
});
