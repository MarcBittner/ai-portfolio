import { describe, expect, it } from "vitest";
import { EMPTY, addModuleMoves, addWorkspaceMoves, append, diff, fileName, hunks, isVersion, nextMinor, ready } from "./draft";
import type { Draft, Result } from "./types";

const result = { fix: { module: "moved {}\n", workspaces: { b: "moved { b }\n" } } } as unknown as Result;
const draft: Draft = {
  ...EMPTY, current: { "main.tf": "x" }, candidate: { "main.tf": "y" },
  workspaces: [{ name: "a", team: "", main: "A\n", state: "" }, { name: "b", team: "", main: "B\n", state: "" }],
};

describe("adding moved blocks", () => {
  it("creates moved.tf, and adds to one that is there", () => {
    const once = addModuleMoves(draft, result);
    expect(once.candidate["moved.tf"]).toBe("moved {}\n");
    expect(addModuleMoves(once, result).candidate["moved.tf"]).toBe("moved {}\n\nmoved {}\n");
    expect(draft.candidate["moved.tf"]).toBeUndefined();
  });
  it("only touches the workspaces that need their own", () => {
    expect(addWorkspaceMoves(draft, result).workspaces.map((w) => w.main)).toEqual(["A\n", "B\n\nmoved { b }\n"]);
  });
  it("treats a blank file as empty", () => expect(append("  \n", "x")).toBe("x"));
});

describe("diff", () => {
  it("marks changed lines", () => {
    expect(diff("a\nb\nc", "a\nx\nc").map((l) => l.sign + l.text)).toEqual([" a", "-b", "+x", " c"]);
    expect(diff("", "a").map((l) => l.sign + l.text)).toEqual(["+a"]);
    expect(diff("a", "").map((l) => l.sign + l.text)).toEqual(["-a"]);
  });
  it("folds what did not change", () => {
    const got = hunks(diff("1\n2\n3\n4\n5\n6", "1\n2\n3\n4\n5\nx"), 1);
    expect(got.map((l) => l && l.sign + l.text)).toEqual([" 5", "-6", "+x"]);
    expect(hunks(diff("a", "a"))).toEqual([]);
  });
});

it("versions", () => {
  expect(nextMinor("3.2.9")).toBe("3.3.0");
  expect(isVersion("3.2")).toBe(false);
  expect(ready(EMPTY)).toBe(false);
  expect(ready(draft)).toBe(true);
});

it("gives a downloaded copy a name the server accepts", () => {
  expect(fileName("main (1).tf")).toBe("main-1-.tf");
});
