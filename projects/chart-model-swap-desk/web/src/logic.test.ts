import { expect, test } from "vitest";
import { changes, hours, pieces, whoWasRight } from "./logic";
import type { Case, Desk, Look, Question, Review } from "./types";

test("marks cut the note without losing a letter", () => {
  const p = pieces("Lives alone, fell twice.", [[6, 11], [13, 17]]);
  expect(p.map((x) => x.text).join("")).toBe("Lives alone, fell twice.");
  expect(p.filter((x) => x.marked).map((x) => x.text)).toEqual(["alone", "fell"]);
  expect(pieces("abc", [])).toEqual([{ text: "abc", marked: false }]);
});

test("marks count characters as the server does, also after an emoji", () => {
  // The server counts "😀" as one character, a JavaScript string as two.
  expect(pieces("😀 lives alone", [[8, 13]]).filter((x) => x.marked).map((x) => x.text)).toEqual(["alone"]);
});

test("who was right, and what the mistake costs", () => {
  const q = { harmful: "yes" } as Question;
  const c = { current: "no", candidate: "yes", answer: "no" } as Case;
  expect(whoWasRight(q, c)).toBe('Current model. The candidate\'s "yes" was a harmful miss.');
  expect(whoWasRight(q, { ...c, answer: "yes" })).toBe('Candidate. The current model\'s "no" was needless work.');
  expect(whoWasRight(q, { ...c, answer: "unclear" })).toBe("open");
});

test("a range of hours reads both ways", () => {
  expect(hours([-333, 33])).toBe("333 h less to 33 h more");
  expect(hours([0, 0])).toBe("0 h");
});

test("a change names the question, both verdicts and the saving", () => {
  const desk = { questions: [{ id: "a", name: "Safe to go home" }] } as unknown as Desk;
  const r = (verdict: Look["verdict"], saves: number) => ({ saves, questions: [{ id: "a", verdict, why: "Because." }] }) as unknown as Review;
  expect(changes(r(null, 0), r("switch", 3400), desk)).toEqual([
    'Safe to go home: from "Not decided yet" to "Move to the candidate". Because.', "Saving: $0 → $3,400 a month.",
  ]);
  expect(changes(r("keep", 0), r("keep", 0), desk)).toEqual([]);
});
