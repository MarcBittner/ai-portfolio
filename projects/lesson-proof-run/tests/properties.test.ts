import { describe, expect, test } from "bun:test";
import * as fc from "fast-check";
import { type Frac, add, div, eq, fmt, frac, mul, sub } from "../src/proof/fraction.ts";
import { calculationOf, checkLine, checkQuestion, checkSay, checkStep } from "../src/proof/lines.ts";
import { proveLesson } from "../src/proof/prove.ts";
import { readLessonText } from "../src/proof/text.ts";

/** Processor time, not the time on the wall: a busy machine must not fail a test about speed. */
const cpuMs = () => { const u = process.cpuUsage(); return (u.user + u.system) / 1000; };

type Tree = { text: string; v: Frac; level: number };
const leaf = fc.oneof(
  fc.nat(9999).map((n): Tree => ({ text: String(n), v: frac(n), level: 9 })),
  fc.tuple(fc.nat(99), fc.integer({ min: 1, max: 99 })).map(([a, b]): Tree => ({ text: `${a}/${b}`, v: frac(a, b), level: 9 })),
  fc.tuple(fc.nat(99), fc.integer({ min: 0, max: 99 })).map(([a, b]): Tree => ({ text: `${a}.${String(b).padStart(2, "0")}`, v: frac(a * 100 + b, 100), level: 9 })),
  fc.tuple(fc.integer({ min: 1, max: 20 }), fc.integer({ min: 1, max: 8 })).map(([w, a]): Tree => ({ text: `${w} ${a}/9`, v: frac(w * 9 + a, 9), level: 9 })),
);
const tree: fc.Arbitrary<Tree> = fc.letrec<{ t: Tree }>((tie) => ({
  t: fc.oneof({ depthSize: "medium", withCrossShrink: true }, leaf, fc.tuple(fc.constantFrom("+", "−", "×", "÷"), tie("t"), tie("t")).map(([op, a, b]): Tree => {
    if (op === "÷" && b.v.n === 0n) op = "+";
    const level = op === "+" || op === "−" ? 1 : 2;
    const l = a.level < level ? `(${a.text})` : a.text;
    const r = b.level <= level ? `(${b.text})` : b.text;
    const v = op === "+" ? add(a.v, b.v) : op === "−" ? sub(a.v, b.v) : op === "×" ? mul(a.v, b.v) : div(a.v, b.v);
    return { text: `${l} ${op} ${r}`, v, level };
  })),
})).t;

const words = (n: number): string => {
  const ones = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(" ");
  const tens = "- - twenty thirty forty fifty sixty seventy eighty ninety".split(" ");
  if (n < 20) return ones[n]!;
  if (n < 100) return tens[Math.floor(n / 10)]! + (n % 10 ? `-${ones[n % 10]}` : "");
  if (n < 1000) return `${ones[Math.floor(n / 100)]} hundred${n % 100 ? ` and ${words(n % 100)}` : ""}`;
  return `${words(Math.floor(n / 1000))} thousand${n % 1000 ? `${n % 1000 < 100 ? " and" : ""} ${words(n % 1000)}` : ""}`;
};

describe("for any input", () => {
  test("a printed expression reads back to the same value", () => {
    fc.assert(fc.property(tree, (t) => { const c = calculationOf(t.text); return c !== null && eq(c.val.v, t.v); }), { numRuns: 2000 });
  });
  test("a true equation passes, and any changed digit in its result is caught", () => {
    fc.assert(fc.property(tree, fc.nat(), fc.integer({ min: 1, max: 9 }), (t, at, by) => {
      const result = fmt(t.v).replaceAll(",", "");
      expect(["right", "wrong"]).toContain(checkLine(`${t.text} = ${result}`, { grade: 6, limits: null }).verdict);
      if (checkLine(`${t.text} = ${result}`, { grade: 6, limits: null }).verdict !== "right") return false;
      const digits = [...result.matchAll(/\d/g)].map((m) => m.index);
      const i = digits[at % digits.length]!;
      const changed = result.slice(0, i) + ((Number(result[i]) + by) % 10) + result.slice(i + 1);
      if (/\/0+$/.test(changed)) return true;
      const value = calculationOf(changed);
      // 2/4 read as 1/2 is the same number, so only a changed value has to be caught
      if (value && eq(value.val.v, t.v)) return true;
      return checkLine(`${t.text} = ${changed}`, { grade: 6, limits: null }).verdict !== "right";
    }), { numRuns: 2000 });
  });
  test("a changed digit on the left of a sum is caught", () => {
    fc.assert(fc.property(fc.integer({ min: 100, max: 9999 }), fc.integer({ min: 1, max: 999 }), fc.nat(2), fc.integer({ min: 1, max: 9 }), fc.constantFrom("+", "×", "−"), (a, b, i, by, op) => {
      const v = op === "+" ? a + b : op === "×" ? a * b : a - b;
      const s = String(a);
      const changed = s.slice(0, i) + ((Number(s[i]) + by) % 10) + s.slice(i + 1);
      const r = String(v).replace("-", "−");
      return checkLine(`${a} ${op} ${b} = ${r}`, { grade: 6, limits: null }).verdict === "right" && checkLine(`${changed} ${op} ${b} = ${r}`, { grade: 6, limits: null }).verdict === "wrong";
    }));
  });
  test("number words read back, and another number on the screen is caught", () => {
    fc.assert(fc.property(fc.nat(99_999), fc.nat(99_999), (a, b) => {
      const same = checkSay(`The answer is ${words(a)}.`, String(a), 6).verdict;
      const other = checkSay(`The answer is ${words(a)}.`, String(b), 6).verdict;
      return same === "right" && (a === b || other !== "right");
    }), { numRuns: 1000 });
  });
  test("a one-step story passes only with its own operation", () => {
    const n = fc.integer({ min: 3, max: 90 });
    fc.assert(fc.property(n, n, fc.constantFrom("+", "−", "×", "÷"), (a, b, op) => {
      fc.pre(a > b && a % b === 0);
      const cases: [string, string][] = [
        [`There are ${a} bags with ${b} apples in each. How many apples are there altogether?`, "×"],
        [`There are ${a} birds in a tree. ${b} fly away. How many birds are left?`, "−"],
        [`${a} cards are shared equally between ${b} children. How many cards does each child get?`, "÷"],
        [`The farmer picks ${a} apples in the morning and ${b} in the afternoon. How many apples are there altogether?`, "+"],
      ];
      return cases.every(([q, own]) => (checkQuestion(q, `${a} ${op} ${b}`, { grade: 6, limits: null }).verdict === "right") === (op === own));
    }));
  });
  test("random text never throws and never takes long", () => {
    const piece = fc.constantFrom("6", "1/2", "×", "=", "(", ")", "is", "and", "times", "each", "of", "%", "metres", "r", "-", "?", ".", "a", "half", "ten", "$", "²", "with", "left", "#0#", "how many");
    fc.assert(fc.property(fc.array(piece, { maxLength: 60 }), (a) => {
      const s = a.join(" ");
      const t = cpuMs();
      checkLine(s, 4); checkSay(s, s, 4); checkQuestion(s, "6 × 8", 4); checkStep(s, { question: s, calculation: s, answer: s }, 4);
      return cpuMs() - t < 300;
    }), { numRuns: 3000 });
  });
});

describe("hostile input is refused fast", () => {
  const fast = <T>(f: () => T): T => { const t = cpuMs(); const r = f(); expect(cpuMs() - t).toBeLessThan(250); return r; };
  test("200 nested brackets", () => {
    const r = fast(() => checkLine(`${"(".repeat(200)}6${")".repeat(200)} = 6`, 4));
    expect(r.verdict).toBe("not_checked");
    expect(r.reason).toContain("Refused: more than 32 brackets");
  });
  test("10^999999999, towers of powers and very long numbers", () => {
    for (const s of ["10^999999999 = 1", "9^9^9 = 1", "9^20^20 = 1", `${"9".repeat(500)} = 1`, `${"9^20 × ".repeat(200)}9 = 1`, `${"1/97 + ".repeat(280)}1 = 1`]) {
      expect(fast(() => checkLine(s, 6)).verdict).not.toBe("right");
    }
    expect(checkLine("10^999999999 = 1", 6).reason).toContain("Refused: powers above 20");
  });
  test("a 1 MB paste", () => {
    expect(() => fast(() => readLessonText("6 × 8 = 48\n".repeat(95_000)))).toThrow("larger than");
  });
  test("a long story", () => {
    const q = `There are ${"6 boxes with 8 red pens in each and ".repeat(50)} 4. How many pens are there?`;
    expect(fast(() => checkQuestion(q.slice(0, 1990), "6 × 8", 4)).verdict).toBe("not_checked");
    expect(fast(() => checkQuestion(`${"the ".repeat(140)}6 and 8?`, "6 × 8", 4)).verdict).toBe("not_checked");
  });
});

describe("a pasted lesson", () => {
  test("plain text with labels", () => {
    const l = readLessonText("Grade: 4\nSay: Six times eight is forty-six.\nShow: 6 × 8 = 48\nQuestion: What is 6 × 8?\nChoice: 48\nChoice: 14\nAnswer: 48\nCalculation: 6 × 8\nStep: 6 × 8 = 48");
    const r = proveLesson(l);
    expect(r.lines.filter((x) => x.verdict === "wrong").map((x) => x.id)).toEqual(["b1.say"]);
    expect(r.counts.total).toBe(8);
  });
  test("lines without labels are read as lines on the screen", () => {
    const r = proveLesson(readLessonText("6 × 7 = 42 + 8 = 50\n1/3 + 1/6 = 1/2"));
    expect(r.lines.map((x) => x.verdict)).toEqual(["wrong", "right"]);
  });
  test("JSON, and JSON with parts missing", () => {
    expect(proveLesson(readLessonText('{"grade":4,"blocks":[{"say":"Six times eight is forty-eight.","show":"6 × 8 = 48"}]}')).verdict).toBe("passed");
    expect(() => readLessonText('{"grade":4,')).toThrow("not valid JSON");
    expect(() => readLessonText('{"grade":4,"practice":[{"choices":"48"}]}')).toThrow("choices");
    expect(() => readLessonText("   ")).toThrow("empty");
  });
  test("a lesson with no grade has no limits, and a lesson cannot loosen the limits of its grade", () => {
    expect(proveLesson(readLessonText("Show: 3 − 5 = −2")).verdict).toBe("passed");
    const l = readLessonText('{"grade":2,"limits":{"belowZero":true},"blocks":[{"say":"","show":"3 − 5 = −2"}]}');
    expect(proveLesson(l).verdict).toBe("failed");
  });
});
