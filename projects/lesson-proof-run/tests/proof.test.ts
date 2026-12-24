import { describe, expect, test } from "bun:test";
import { checkLine, checkSay, checkStep, checkTheme } from "../src/proof/lines.ts";
import { proveLesson } from "../src/proof/prove.ts";
import type { Lesson, Practice } from "../src/proof/types.ts";

const practice = (p: Partial<Practice>): Practice => ({
  id: "p1", question: "What is 6 × 8?", choices: ["48", "14", "54"], answer: "48",
  calculation: "6 × 8", hint: "", steps: ["6 × 8 = 48"], ...p,
});
const lesson = (over: Partial<Lesson>): Lesson => ({
  id: "t", grade: 4, skill: "test", blocks: [], practice: [], ...over,
});
const verdictOf = (l: Lesson, id: string, core?: Lesson) => {
  const r = proveLesson(l, core);
  const line = r.lines.find((x) => x.id === id);
  if (!line) throw new Error(`no line ${id}`);
  return { ...line, lesson: r.verdict, wrong: r.lines.filter((x) => x.verdict === "wrong").map((x) => x.id) };
};

describe("the planted kinds of mistake, each with its line and reason", () => {
  test("the voice says another product than the screen", () => {
    const v = verdictOf(lesson({ blocks: [{ id: "b1", say: "Six times eight is forty-six.", show: "6 × 8 = 48" }] }), "b1.say");
    expect(v.verdict).toBe("wrong");
    expect(v.reason).toBe("The voice says 46. The screen says 6 × 8 = 48.");
    expect(v.wrong).toEqual(["b1.say"]);
    expect(v.lesson).toBe("failed");
  });
  test("two choices have the same value", () => {
    const v = verdictOf(lesson({ grade: 5, practice: [practice({
      question: "What is 1/4 + 1/4?", choices: ["1/2", "2/8", "2/4", "1/8"], answer: "1/2", calculation: "1/4 + 1/4", steps: ["1/4 + 1/4 = 2/4 = 1/2"],
    })] }), "p1.choice.3");
    expect(v.verdict).toBe("wrong");
    expect(v.reason).toBe("Two choices are both right: 1/2 and 2/4.");
    expect(v.wrong).toEqual(["p1.choice.3"]);
  });
  test("a chain of equals signs with a right end and a false middle", () => {
    const v = verdictOf(lesson({ practice: [practice({
      question: "There are 6 crates with 7 parts in each. Then 8 more parts arrive. How many parts are there now?",
      choices: ["50", "42", "21"], answer: "50", calculation: "6 × 7 + 8", steps: ["6 × 7 = 42 + 8 = 50"],
    })] }), "p1.step.1");
    expect(v.verdict).toBe("wrong");
    expect(v.reason).toContain("6 × 7 is 42, but 42 + 8 is 50");
    expect(v.wrong).toEqual(["p1.step.1"]);
  });
  test("the theme rewrite changed a number, so the division leaves a remainder", () => {
    const base = practice({
      question: "24 cards are shared equally between 6 children. How many cards does each child get?",
      choices: ["4", "6", "18"], answer: "4", calculation: "24 ÷ 6", steps: ["24 ÷ 6 = 4"],
    });
    const core = lesson({ limits: { division: "even" }, practice: [base] });
    const themed = { ...core, practice: [{ ...base, question: "25 football cards are shared equally between 6 players. How many cards does each player get?" }] };
    expect(proveLesson(core).verdict).toBe("passed");
    const v = verdictOf(themed, "p1.question", core);
    expect(v.verdict).toBe("wrong");
    expect(v.reason).toContain("The story says 25. The calculation uses 24.");
    expect(v.reason).toContain("25 ÷ 6 does not come out even");
    expect(v.reason).toContain("The theme rewrite changed 24 to 25.");
    expect(v.wrong).toEqual(["p1.question"]);
  });
  test("an answer below zero in grade 2", () => {
    const v = verdictOf(lesson({ grade: 2, practice: [practice({
      question: "What is 14 − 18?", choices: ["−4", "4", "32"], answer: "−4", calculation: "14 − 18", steps: ["14 − 18 = −4"],
    })] }), "p1.answer");
    expect(v.verdict).toBe("wrong");
    expect(v.reason).toContain("−4 is below zero. Grade 2 has no numbers below zero.");
  });
  test("a relation the rules do not know goes to a person", () => {
    const v = verdictOf(lesson({ practice: [practice({
      question: "There are 14 foals. There are twice as many mares as foals. How many mares are there?",
      choices: ["28", "16", "7"], answer: "28", calculation: "2 × 14", steps: ["2 × 14 = 28"],
    })] }), "p1.question");
    expect(v.verdict).toBe("not_checked");
    expect(v.reason).toContain("twice as many");
    expect(v.lesson).toBe("needs_person");
  });
});

describe("one line at a time", () => {
  const on = (text: string, grade = 5) => checkLine(text, grade).verdict;
  test.each([
    ["1/3 + 1/6 = 1/2", "right"], ["0.33 = 1/3", "wrong"], ["1/3 ≈ 0.33", "right"], ["1/3 ≈ 0.34", "wrong"],
    ["24 ÷ 5 = 4 r 4", "right"], ["24 ÷ 5 = 4 remainder 3", "wrong"], ["24 ÷ 5 = 3 r 9", "wrong"], ["24 ÷ 5 = 4", "wrong"],
    ["2 × (6 + 4) = 20", "right"], ["2(6 + 4) = 20", "right"], ["25% of 80 = 20", "right"], ["3/4 of 20 = 15", "right"],
    ["2 1/2 + 1 1/2 = 4", "right"], ["1,200 + 300 = 1,500", "right"], ["0.1 + 0.2 = 0.3", "right"], ["25% = 0.25 = 1/4", "right"],
    ["6 m × 8 m = 48 m²", "right"], ["6 m × 8 m = 48 m", "wrong"], ["1 m = 100 cm", "right"], ["1 m = 10 cm", "wrong"], ["$3.50 + $1.25 = $4.75", "right"],
    ["3/4 > 2/3", "right"], ["3/4 < 2/3", "wrong"], ["10 − 3 − 2 = 5", "right"], ["12 ÷ 2 × 3 = 18", "right"], ["6 ÷ 0 = 0", "wrong"],
    ["6 + ? = 14", "not_checked"], ["A week has 8 days", "not_checked"], ["Area = length + width", "not_checked"], ["Let us look at a field", "words"],
    ["6 rows of 8 = 48", "right"], ["Area = 6 × 8 = 48", "right"], ["Area = 6 × 8 = 46", "wrong"], ["6 horses + 2 horses = 9 horses", "wrong"],
  ])("%s is %s", (text, verdict) => { expect(on(text)).toBe(verdict as never); });

  test.each([
    ["One and a half", "3/2", "right"], ["one hundred and six", "106", "right"], ["one hundred and six", "160", "wrong"],
    ["three quarters", "3/4", "right"], ["Six groups of eight make forty-eight.", "6 × 8 = 48", "right"], ["three point five", "3.5", "right"],
    ["Six plus eight is forty-eight.", "6 × 8 = 48", "wrong"], ["Six metres by eight metres.", "6 cm × 8 cm", "wrong"], ["Two thousand and fifteen", "2,015", "right"],
    ["Look at this one.", "6 × 8 = 48", "words"], ["That is double.", "6 × 2 = 12", "not_checked"],
  ])("voice '%s' with screen '%s' is %s", (say, show, verdict) => { expect(checkSay(say, show, 5).verdict).toBe(verdict as never); });

  test("a true step that uses the sum where the question multiplies is not a pass", () => {
    const p = practice({ question: "What is 6 × 8?" });
    expect(checkStep("6 + 8 = 14", p, 4).verdict).toBe("not_checked");
    expect(checkStep("6 × 8 = 48", p, 4).verdict).toBe("right");
  });
  test("a theme rewrite may change words, never numbers or units", () => {
    expect(checkTheme("A rectangle is 6 metres long.", "A paddock is 6 metres long.")).toBeNull();
    expect(checkTheme("A rectangle is 6 metres long.", "A paddock is six metres long.")).toBeNull();
    expect(checkTheme("A rectangle is 6 metres long.", "A paddock is 9 metres long.")).toBe("The theme rewrite changed 6 metres to 9 metres.");
    expect(checkTheme("A rectangle is 6 metres long.", "A paddock is 6 feet long.")).toContain("changed");
    expect(checkTheme("Share 24 between 6.", "Share the cards between 6.")).toContain("dropped 24");
  });
});
