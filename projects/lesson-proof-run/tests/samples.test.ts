import { describe, expect, test } from "bun:test";
import { readFileSync, readdirSync } from "node:fs";
import { proveLesson, withLines } from "../src/proof/prove.ts";
import type { Lesson } from "../src/proof/types.ts";

const root = new URL("..", import.meta.url).pathname;
const json = (p: string) => JSON.parse(readFileSync(root + p, "utf8"));
const names = (d: string) => readdirSync(root + d).sort();
const children: { child: number; id: string; core: string; skill: string; theme: string; grade: number }[] = json("data/children.json");

describe("the sample data", () => {
  test("40 children, 14 skills, 8 themes, grades 2 to 6, and no names", () => {
    expect(children.length).toBe(40);
    expect(new Set(children.map((c) => c.skill)).size).toBe(14);
    expect(new Set(children.map((c) => c.theme)).size).toBe(8);
    expect([...new Set(children.map((c) => c.grade))].sort()).toEqual([2, 3, 4, 5, 6]);
    for (const c of children) expect(c.id).toMatch(/^child-\d\d$/);
  });

  test("exactly 11 first drafts hold a mistake, each found on its line", () => {
    const found = Object.fromEntries(names("lessons").map((f) => [f.slice(0, 8), proveLesson(json(`lessons/${f}`))] as const)
      .filter(([, r]) => r.verdict !== "passed")
      .map(([id, r]) => { const l = r.lines.find((x) => x.verdict === "wrong" || x.verdict === "not_checked")!; return [id, `${l.id}: ${l.reason}`]; }));
    expect(found).toEqual({
      "child-04": "b2.say: The voice says 63. The screen says 17 + 19 = 36.",
      "child-07": "b2.say: The voice says 46. The screen says 6 × 8 = 48.",
      "child-12": "p1.choice.3: Two choices are both right: 1/2 and 2/4.",
      "child-16": "p2.hint: 5 × 9 is 45, not 54.",
      "child-19": "p1.step.1: 6 × 7 is 42, but 42 + 8 is 50. Both sides of an equals sign must have the same value.",
      "child-22": "b3.show: 7 m × 5 m is 35 m², not 35 m. The units are different.",
      "child-23": "p1.question: The story says 25. The calculation uses 24. 25 ÷ 6 does not come out even: 4 remainder 1. This lesson has no remainders.",
      "child-27": "b2.show: 5 × 8 is 40, not 45.",
      "child-31": "p2.question: −4 is below zero. Grade 2 has no numbers below zero.",
      "child-35": "p2.question: The rules do not know \"twice as many\". A person must read this line.",
      "child-38": "p1.answer: 15% of 80 is 12, not 14.",
    });
  });

  test("every reserve lesson passes, and every child has one for the same skill and grade", () => {
    for (const f of names("reserve")) expect([f, proveLesson(json(`reserve/${f}`)).verdict]).toEqual([f, "passed"]);
    for (const c of children) expect(names("reserve")).toContain(`${c.core}.json`);
  });

  test("the drafts are the stored answers of the writer put together", () => {
    for (const c of children) {
      const core: Lesson = json(`data/writer/cores/${c.core}.json`);
      const { lines } = json(`data/writer/themes/${c.id}.json`);
      expect(json(`lessons/${c.id}.json`)).toEqual({ ...withLines(core, lines), id: c.id, child: c.child, theme: c.theme });
    }
  });

  test("a proved core passes under every theme that carries no planted mistake", () => {
    const planted = new Set([4, 7, 16, 23, 35]);
    const repairs = json("data/writer/repairs.json");
    for (const c of children.filter((x) => !planted.has(x.child))) {
      let core: Lesson = json(`data/writer/cores/${c.core}.json`);
      for (const r of repairs[c.core] ?? []) core = withLines(core, r);
      expect([c.id, proveLesson(withLines(core, json(`data/writer/themes/${c.id}.json`).lines), core).verdict]).toEqual([c.id, "passed"]);
    }
  });
});
