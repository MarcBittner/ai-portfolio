import type { Outcome, Report, Version } from "./types";

export type Headline = { title: string; text: string; tone: "good" | "bad" | "wait" };

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export const problem = (r: Report) => !r.problem ? "" : r.problem.line > 0
  ? `${r.problem.where === "tests" ? "Tests" : "New code"}, line ${r.problem.line}: ${r.problem.message}` : r.problem.message;

export function headline(r: Report): Headline {
  const missed = r.versions.filter((v) => v.result === "missed").length;
  const total = r.versions.length;
  const one = r.tests.length === 1;
  const runs = r.runLines.length === r.codeLines.length ? "every changed line" : `${r.runLines.length} of ${r.codeLines.length} changed lines`;
  const green = `${one ? "The test is" : `The ${r.tests.length} tests are`} green and ${one ? "runs" : "run"} ${runs}.`;
  switch (r.verdict) {
    case "broken":
      return { title: r.problem?.where === "tests" ? "The tests cannot be run" : "The code cannot be run", text: problem(r), tone: "bad" };
    case "red": {
      const red = r.tests.filter((t) => !t.passed).length;
      return { title: "Do not merge", text: `${plural(red, "test is", "tests are")} red. Fix the code or the test first; the wrong versions are tried once all tests are green.`, tone: "bad" };
    }
    case "gaps":
      return { title: "Do not merge yet", text: `${green} But ${missed} of ${total} wrong versions of those lines pass too.`, tone: "bad" };
    case "unfinished":
      return { title: "Not fully checked", text: `${green} Not every wrong version was tried, so this is not a go. Check a smaller change.`, tone: "wait" };
    case "look":
      return { title: "One look needed", text: `${green} ${plural(missed, "wrong version")} of ${total} passed, but no call was found that shows a difference.`, tone: "wait" };
    case "empty":
      if (r.changedLines.length === 0) {
        return { title: "Nothing changed", text: "The new code has no line that the old code does not have, so there is nothing to check.", tone: "wait" };
      }
      return { title: "Nothing to try", text: `${green} The changed lines hold no condition, number or calculation that could be made wrong.`, tone: "wait" };
    case "ready":
      return { title: "No blind spot found", text: `${green} They noticed all ${total} wrong versions of those lines. Review the rest as usual.`, tone: "good" };
  }
}

// Limits come first: "one too many" is the mistake people make most and read fastest.
const rank = (v: Version) => (!v.gap ? 2 : v.kind === "boundary" ? 0 : 1);
const open = (r: Report) => r.versions.filter((v) => v.result === "missed").sort((a, b) => rank(a) - rank(b));

export const firstGap = (r: Report): Version | null => open(r)[0] ?? null;

export function nextGap(r: Report, id: number): Version | null {
  const all = open(r);
  return all[(all.findIndex((v) => v.id === id) + 1) % all.length] ?? null;
}

export const gapNumber = (r: Report, id: number) => open(r).findIndex((v) => v.id === id) + 1;

export const applyVersion = (code: string, v: Version) => code.slice(0, v.start) + v.replacement + code.slice(v.end);

export const lineAt = (code: string, line: number) => (code.split("\n")[line - 1] ?? "").trim();

export function answer(o: Outcome): string {
  if (o.kind === "throws") return `throws ${o.java}`;
  return o.java === "" ? "ends without an error" : `returns ${o.java}`;
}

export const MISTAKE: Record<string, string> = {
  never: "the check never applies",
  boundary: "the limit is one step off",
  drop: "one condition is missing",
  opposite: "the check is turned round",
  sign: "the wrong operator",
  number: "a value is one off",
  rounding: "another rounding rule",
  skip: "the call is left out",
  minmax: "min and max are swapped",
};
