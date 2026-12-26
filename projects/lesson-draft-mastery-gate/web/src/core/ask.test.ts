import { describe, expect, it } from "vitest";
import { judgePassage, judgeQuestion } from "./ask";
import { DEFAULTS } from "./check";
import { parse } from "./parse";
import { SAMPLE } from "./sample";

const good = {
  stem: "A chatbot finishes a sentence. How did it settle on the ending?",
  options: ["It asked a person to choose", "It looked the word up in a book", "It predicted a word likely to come next", "It copied the word from a website"],
  answer: "C", passage: "it predicts which word is likely to come next", why: "The lesson says it predicts the next word.",
};
const say = (o: object) => "Here you are:\n```json\n" + JSON.stringify({ ...good, ...o }) + "\n```";
const judge = (reply: string) => judgeQuestion(SAMPLE, 1, reply, DEFAULTS);

describe("a model's question", () => {
  it("is taken when it passes, and keeps its number and objective", () => {
    const r = judge(say({}));
    expect(r.faults).toEqual([]);
    const q = parse(r.text!).questions[0];
    expect([q.n, q.objective, q.answer, q.stem]).toEqual([1, "1", 2, good.stem]);
  });
  it.each([
    ["a passage that is not in the lesson", { passage: "Chatbots think like people do" }, /not in the lesson/],
    ["a key that stands out by length", { options: ["No", "Yes", "It predicted a word likely to come next", "Maybe"] }, /longest/],
    ["the same answer twice", { options: ["One", "One", "It predicted a word likely to come next", "It copied it"] }, /twice/],
    ["a key letter that does not exist", { answer: "F" }, /key/],
    ["too few answers", { options: ["It predicted a word likely to come next", "It copied the word from there"], answer: "A" }, /answers/],
    ["markup that would break the draft", { stem: "What?\n## Media" }, null],
  ])("is refused or made safe for %s", (_, change, why) => {
    const r = judge(say(change));
    if (why) { expect(r.faults.join(" ")).toMatch(why); expect(r.text).toBeNull(); }
    else expect(parse(r.text ?? SAMPLE).credits.length).toBe(2);
  });
  it("is refused when it is no JSON at all", () => {
    for (const junk of ["", "Sorry, I cannot.", "{", "[]", '{"stem":1}', "null"]) expect(judge(junk).faults.length).toBeGreaterThan(0);
  });
});

describe("a model's passage", () => {
  const text = "To find out where a photo came from, run a reverse image search. It lists earlier copies of the picture and shows where each was used before.";
  it("is added with a mark that a person must read it", () => {
    const r = judgePassage(SAMPLE, 8, text, DEFAULTS);
    expect(r.faults).toEqual([]);
    expect(r.text).toContain("[to check]");
    expect(parse(r.text!).questions[7].passage).toContain("everse image search");
  });
  it("is refused when it brings in a figure, or does not teach the key", () => {
    expect(judgePassage(SAMPLE, 8, text + " It works 95 percent of the time.", DEFAULTS).faults.join()).toMatch(/95/);
    expect(judgePassage(SAMPLE, 8, "Photos are fun to look at and many people like to take them on holiday with friends and family.", DEFAULTS).faults.length).toBeGreaterThan(0);
    expect(judgePassage(SAMPLE, 8, "Short.", DEFAULTS).faults.length).toBeGreaterThan(0);
  });
});
