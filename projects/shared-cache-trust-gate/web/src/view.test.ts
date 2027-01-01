import { expect, test } from "vitest";
import type { Checked, Target } from "./types";
import { addedLines, advice, cacheSays, changes, isTree, mayKeep, nextStep, parseEnv, pathProblem, realCell, realSays } from "./view";

const ran = (status: string, message = "") => ({ status, message, log: "", ms: 1 });
const target = (name: string, verdict: string, more: object = {}) =>
  ({ name, test: false, cached: true, served: ran("ok"), real: ran("ok"), again: ran("ok"), verdict, run: "x.py", reads: [], add: [], unstable_because: [], ...more }) as unknown as Target;
const result = (targets: Target[], safe: boolean): Checked => {
  const counts = { wrong: 0, failed: 0, blocked: 0, stopped: 0, unstable: 0, hold: 0, share: 0 };
  targets.forEach((t) => counts[t.verdict]++);
  return { targets, safe_to_merge: safe, counts, seconds: 1, hidden_failures: targets.filter((t) => t.verdict === "wrong" && t.real.status === "failed").map((t) => t.name) };
};
const pair = { main: { files: { a: "1", b: "1" }, env: {} }, change: { files: { a: "2", c: "1" }, env: { R: "1" } } };

test("the cache's green and the real red stand beside each other", () => {
  const r = result([target("t", "wrong", { real: ran("failed", "no") }), target("u", "wrong"), target("v", "share", { cached: false })], false);
  expect(cacheSays(r.targets)).toEqual({ word: "Green", good: true, line: "3 of 3 passed. 2 came from the cache, 1 ran." });
  expect(realSays(r)).toEqual({ word: "Red", good: false, line: "1 target failed: t. 1 more result from the cache is out of date." });
  expect(advice(r)).toBe("Do not merge on this green.");
});

test("the next step is the missing input, then the failure, then the unstable script", () => {
  const failing = target("t", "failed", { real: ran("failed"), reads: [{ kind: "file", name: "a", changed: true }, { kind: "file", name: "c", changed: true }] });
  const shaky = target("s", "unstable", { unstable_because: ["clock"] });
  expect(nextStep(result([shaky, failing, target("h", "hold", { add: [["env", "R"]] })], false), pair)).toEqual({ kind: "declare", add: { h: [["env", "R"]] } });
  expect(nextStep(result([shaky, failing], false), pair)).toEqual({ kind: "restore", target: "t", files: ["a"] });
  expect(nextStep(result([shaky], true), pair)).toMatchObject({ kind: "open", target: "s", file: "x.py" });
  expect(nextStep(result([target("x", "share")], true), pair)).toEqual({ kind: "none" });
});

test("changes, variables, added lines and paths", () => {
  expect(changes(pair).map((c) => c.name + " " + c.how)).toEqual(["a edited", "b deleted", "c new", "machine variables edited"]);
  expect(parseEnv("A=1=2\n\nB\n=x")).toEqual({ A: "1=2", B: "" });
  expect(addedLines("a\nb\nb", "a\nb\n  x,\nb\nb")).toEqual(["x", "b"]);
  expect(pathProblem("../x", pair.main)).toMatch("inside");
  expect(pathProblem("a/x", pair.main)).toMatch("at once");
  expect(pathProblem("new/x", pair.main)).toBeNull();
});

test("a result that only differs from main's run does not claim two different runs", () => {
  const odd = target("o", "unstable", { unstable_because: ["earlier"], compared: "cache and real run" });
  expect([mayKeep(odd).text, realCell(odd)]).toEqual(["No: main's run differs", "different output"]);
  const shaky = target("s", "unstable", { unstable_because: ["clock"], compared: "two runs" });
  expect([mayKeep(shaky).text, realCell(shaky)]).toEqual(["No: two runs differ", "two outputs"]);
});

test("a broken stored value is not taken for files", () => {
  expect([pair.main, null, { files: 3, env: {} }, { files: {} }, { files: { a: 1 }, env: {} }].map(isTree)).toEqual([true, false, false, false, false]);
});
