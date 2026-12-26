import { describe, expect, it } from "vitest";
import { check, DEFAULTS, type Report } from "./check";
import * as fix from "./fixes";
import { parse } from "./parse";
import { SAMPLE } from "./sample";
import { passChance } from "./shortcuts";

const ids = (r: Report, level = "stop") => r.findings.filter((f) => f.level === level).map((f) => f.id);
const run = (t: string, s = {}) => check(t, { ...DEFAULTS, ...s });
const way = (r: Report, id: string) => r.shortcuts.find((s) => s.id === id)!;

/** A small clean lesson: three questions, options of equal length, all taught. */
export const CLEAN = `# Tides
Grade: 9
## Objectives
1. Identify what causes tides.
## Lesson
### The pull
The moon pulls the sea and makes the tide rise. The sun pulls less because it is far away. Wind makes waves and does not make tides.
## Mastery check
1. What makes the tide rise?
A) The moon
B) A river
C) A cloud
D) A whale
Answer: A
Objective: 1
Passage: "The moon pulls the sea and makes the tide rise."
2. Which body has the smaller pull?
A) The town
B) The sun
C) The road
D) The hill
Answer: B
Objective: 1
Passage: "The sun pulls less because it is far away."
3. What does wind make?
A) Clocks
B) Stones
C) Waves
D) Bricks
Answer: C
Objective: 1
Passage: "Wind makes waves and does not make tides."
`;

describe("the chance of passing", () => {
  it("matches counts done by hand", () => {
    // 8 of 9 or better by blind guessing among four: (9*3 + 1) / 4^9
    expect(passChance(Array(9).fill(1 / 4), 8, 1)).toBeCloseTo(28 / 262144, 12);
    // coin toss on two questions, one needed: 3/4; in two tries 1 - 1/16
    expect(passChance([0.5, 0.5], 1, 1)).toBeCloseTo(0.75, 12);
    expect(passChance([0.5, 0.5], 1, 2)).toBeCloseTo(15 / 16, 12);
    expect(passChance([1, 1, 0], 2, 1)).toBe(1);
    expect(passChance([1, 1, 0], 3, 5)).toBe(0);
  });
});

describe("the sample draft", () => {
  const r = run(SAMPLE);
  it("lets the student who skipped it pass, and fails the one who learned it", () => {
    // key is by far the longest option in 1 2 3 4 6 7 8 9; in 5 a wrong option is
    expect(r.need).toBe(8);
    expect(way(r, "longest").expected).toBe(8);
    expect(way(r, "longest").chance).toBe(1);
    // taught and keyed right: 1 2 3 4 5 7 9. Question 6 has the wrong key, 8 is a guess among four
    expect(r.learner.perQuestion).toEqual([1, 1, 1, 1, 1, 0, 1, 0.25, 1]);
    expect(r.learner.chance).toBeCloseTo(1 - 0.75 ** 2, 12);
  });
  it("names what stops it and nothing else", () => {
    expect(ids(r).sort()).toEqual(["alt:robot-head.svg", "fact:1", "key:6", "passage:8", "rights:robot-head.svg", "shortcut"]);
  });
  it("can be repaired in the order of the guided path, and ends clear", () => {
    let t = fix.trimKeys(SAMPLE);
    // the cut leaves question 6 alone, because its key is in doubt
    expect(parse(t).questions[5].options).toEqual(parse(SAMPLE).questions[5].options);
    expect(parse(t).questions[0].options[1]).toBe("It predicts which word is likely to come next");
    expect(parse(t).questions[0].why).toBe("Because it learned patterns from a large amount of text.");
    expect(ids(run(t))).not.toContain("shortcut");
    t = fix.setKey(t, 6, 3);
    expect(ids(run(t))).not.toContain("key:6");

    const removed = run(fix.removeQuestion(t, 8));
    expect(ids(removed)).toContain("count:3");
    expect(ids(removed)).not.toContain("passage:8");

    t = fix.addPassage(t, 8);
    expect(ids(run(t))).not.toContain("passage:8");
    expect(ids(run(t))).toContain("read:1");
    t = fix.markRead(t, run(t).findings.find((f) => f.id === "read:1")!.quote!);
    t = fix.removeSentence(t, r.findings.find((f) => f.id === "fact:1")!.quote!);
    t = fix.removePicture(t, "robot-head.svg");
    expect(ids(run(t))).toEqual([]);
    expect(run(t).learner.chance).toBe(1);
  });
});

describe("shortcuts", () => {
  it("does not count a small difference in length as a give-away", () => {
    const r = run(CLEAN);
    expect(ids(r)).toEqual([]);
    expect(way(r, "longest").expected).toBeCloseTo(0.75, 12);
  });
  it("finds a key that is always the same letter", () => {
    const t = CLEAN.replace("A) The town\nB) The sun", "A) The sun\nB) The town").replace("Answer: B", "Answer: A")
      .replace("A) Clocks\nB) Stones\nC) Waves", "A) Waves\nB) Stones\nC) Clocks").replace("Answer: C", "Answer: A");
    const r = run(t);
    expect(way(r, "letter").expected).toBe(3);
    expect(ids(r)).toEqual(["shortcut"]);
    const after = fix.spreadKeys(t);
    expect(ids(run(after))).toEqual([]);
    expect(parse(after).questions.map((q) => q.options[q.answer])).toEqual(["The moon", "The sun", "Waves"]);
  });
  it("finds keys that repeat the words of the question", () => {
    const t = CLEAN.replace("What makes the tide rise?", "Which moon makes the tide rise?")
      .replace("Which body has the smaller pull?", "Is the sun pull smaller?").replace("What does wind make?", "Which waves does wind make?");
    expect(way(run(t), "echo").expected).toBe(3);
    expect(ids(run(t))).toEqual(["shortcut"]);
  });
  it("drops options with absolute words", () => {
    const t = CLEAN.replace("B) A river\nC) A cloud\nD) A whale", "B) Only rain\nC) All rain\nD) No rain ever");
    // "ever" is not an absolute word: two options are left
    expect(way(run(t), "absolute").perQuestion[0]).toBe(0.5);
  });
  it("tightens and loosens with the settings", () => {
    const t = fix.setKey(fix.trimKeys(SAMPLE), 6, 3);
    expect(ids(run(t))).not.toContain("shortcut");
    expect(ids(run(t, { cut: 30 }))).toContain("shortcut");
    expect(ids(run(t, { showAnswers: true }))).toContain("answers");
    expect(ids(run(t, { showAnswers: true, tries: 1 }))).not.toContain("answers");
  });
});

describe("teaching and testing", () => {
  it("a fix to the lesson that removes a passage stops the question that rests on it", () => {
    const r = run(fix.removeSentence(CLEAN, "Wind makes waves and does not make tides."));
    expect(ids(r)).toContain("passage:3");
    expect(r.learner.perQuestion[2]).toBe(0.25);
  });
  it("asks for a passage when none is named, and can suggest the closest", () => {
    const t = CLEAN.replace(/^Passage: .*\n/gm, "");
    expect(ids(run(t))).toEqual(["passage:1", "passage:2", "passage:3"]);
    expect(ids(run(fix.linkPassages(t)))).toEqual([]);
  });
  it("suggests nothing when the lesson does not teach the answer", () => {
    const t = CLEAN.replace("What does wind make?", "Who discovered penicillin?").replace("C) Waves", "C) Fleming").replace(/Passage: "Wind.*\n/, "");
    expect(ids(run(fix.linkPassages(t)))).toEqual(["passage:3"]);
  });
  it("finds a passage for each taught question of the sample and none for the untaught one", () => {
    const t = fix.linkPassages(SAMPLE.replace(/^Passage: .*\n/gm, ""));
    expect(ids(run(t)).filter((x) => /^(passage|key)/.test(x))).toEqual(["key:6", "passage:8"]);
  });
  it("stops a passage that is in the lesson but is about something else, until a person confirms it", () => {
    const t = CLEAN.replace('Passage: "Wind makes waves and does not make tides."', 'Passage: "The moon pulls the sea"');
    expect(ids(run(t))).toEqual(["passage:3"]);
    expect(ids(run(fix.confirmKey(t, 3)))).toEqual([]);
  });
  it("an objective that asks for a decision needs a question with a case", () => {
    const t = CLEAN.replace("Identify what causes tides", "Decide when a beach is safe");
    expect(ids(run(t))).toEqual(["level:1"]);
    expect(ids(run(t.replace("What does wind make?", "You stand on a windy beach. What does wind make?")))).toEqual([]);
  });
  it("a person can overrule the word check on a key", () => {
    const t = CLEAN.replace("Answer: A", "Answer: B").replace("B) A river\nC)", "B) A river\nC)");
    expect(ids(run(t))).toContain("key:1");
    expect(ids(run(fix.confirmKey(t, 1)))).not.toContain("key:1");
  });
  it("confirming a key is undone when the key changes", () => {
    const t = fix.confirmKey(CLEAN.replace("Answer: A", "Answer: B"), 1);
    expect(ids(run(fix.setKey(t, 1, 1)))).toContain("key:1");
  });
});

describe("facts, access and rights", () => {
  const withLesson = (s: string) => CLEAN.replace("Wind makes waves", `${s} Wind makes waves`);
  it("wants a source for a figure and accepts one with a link", () => {
    const t = withLesson("About 70 percent of the pull is lunar.");
    const f = run(t).findings.find((x) => x.id === "fact:1")!;
    expect(f.quote).toBe("About 70 percent of the pull is lunar.");
    expect(fix.addSource(t, f.quote!, "trust me")).toBeNull();
    const ok = fix.addSource(t, f.quote!, "https://example.org/tides")!;
    expect(ok).toContain("lunar (Source: https://example.org/tides). Wind");
    expect(ids(run(ok))).toEqual([]);
  });
  it("checks alternative text, heading order, link text and video captions", () => {
    const t = withLesson("[click here](https://example.org) or watch https://youtu.be/abc").replace("### The pull", "### The pull\n##### Deep\n![](x.png)");
    const got = ids(run(t));
    expect(got).toEqual(expect.arrayContaining(["alt:x.png", "rights:x.png", "heading:1", "link:1", "video:1"]));
  });
  it("applies licence terms", () => {
    const pic = (line: string) => ids(run(withLesson("\n\n![A chart of tides](x.png)\n\n").replace("## Mastery", `## Media\n- ${line}\n## Mastery`)));
    expect(pic("x.png | Chart | Ann | https://e.org/x | CC BY 4.0")).toEqual([]);
    expect(pic("x.png | Chart |  | https://e.org/x | CC BY 4.0")).toEqual(["rights:x.png"]);
    expect(pic("x.png | Chart | Ann | https://e.org/x | CC BY-ND 4.0 | changed")).toEqual(["rights:x.png"]);
    expect(pic("x.png | Chart | Ann | https://e.org/x | CC BY-ND 4.0")).toEqual([]);
    expect(pic("x.png | Chart | Ann | https://e.org/x | all rights reserved")).toEqual(["rights:x.png"]);
    expect(pic("x.png | Chart | Ann | https://e.org/x | used with permission of the owner")).toEqual([]);
    expect(pic("x.png | Chart |  |  | CC0")).toEqual([]);
  });
});

describe("other people's drafts", () => {
  it("reads the shapes AI tools write", () => {
    const d = parse(`**Lesson: Tides**\n\n## Learning Objectives\n- Explain tides\n## Introduction\nText here.\n## Quiz\n**Question 1:** What?\na. One\nb. Two **\n**Correct Answer:** b) Two\n**Explanation:** Since two.\n\n2) Next?\n- (A) x\n- (B) y\n## Answer Key\n1. b\n2. A\n`);
    expect(d.lesson.length).toBeGreaterThan(0);
    expect(d.questions.map((q) => [q.stem, q.options.length, q.answer])).toEqual([["What?", 2, 1], ["Next?", 2, 0]]);
    expect(d.questions[0].why).toBe("Since two.");
  });
  it("reads starred answers, notes in italics and lines drawn between parts", () => {
    const d = parse("# Tides\n## Objectives\nBy the end, students will be able to:\n- Explain tides\n\n---\n\n## Lesson\nThe moon pulls.\n\n* * *\n\n## Quiz\n1. What pulls?\n* A) Moon\n* B) Wind\n\n*Correct answer:* A\n*Explanation: It is near.*\n");
    expect(d.lesson.map((b) => b.raw)).toEqual(["The moon pulls."]);
    expect(d.questions.map((q) => [q.stem, q.options, q.answer, q.why])).toEqual([["What pulls?", ["Moon", "Wind"], 0, "It is near."]]);
    expect(d.unread).toEqual([]);
  });
  it("says what is missing instead of breaking", () => {
    expect(ids(run(""))).toEqual(["empty"]);
    expect(ids(run("just a sentence"))).toEqual(["noquiz", "objectives"]);
    const broken = run("## Lesson\nWords here.\n## Quiz\n1. What?\nA) one\nA) one\n");
    expect(ids(broken)).toEqual(expect.arrayContaining(["options:1", "answer:1", "objectives"]));
    expect(broken.learner.perQuestion).toEqual([0]);
  });
  it("gives a question back as it was read", () => {
    const t = CLEAN.replace('"The moon pulls the sea and makes the tide rise."', '"\\"A\\" and \\"B\\""').replaceAll("\\\"", '"');
    const q = parse(t).questions[0];
    expect(q.passage).toBe('"A" and "B"');
    expect(fix.replaceQuestion(t, q)).toBe(t);
  });
  it("holds a draft that is too long to read whole", () => {
    expect(ids(run(CLEAN + "\n".repeat(60_000)))).toContain("long");
  });
  it("survives a very long line quickly", () => {
    const t0 = Date.now();
    run(CLEAN.replace("The sun pulls", `${"a(".repeat(12000)} ${"![".repeat(8000)} The sun pulls`));
    expect(Date.now() - t0).toBeLessThan(3000);
  });
});
