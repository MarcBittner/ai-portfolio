import { expect, test } from "vitest";
import type { Guide, Sentence, Work } from "./types";
import { clock, day, firstProblem, pieces, rewriteAll, splice } from "./view";

const sentence = (text: string, start: number, extra: Partial<Sentence> = {}): Sentence => ({
  text, start, end: start + text.length, key: text, verdict: "false", claims: [],
  suggestion: null, note: null, ...extra,
});

test("offsets count characters the way the server does", () => {
  expect(splice("🧾 Select Submit. Done.", 2, 16, "Select Send.")).toBe("🧾 Select Send. Done.");
});

test("all suggestions land in the right place even when lengths change", () => {
  const text = "Aaa. Bbb. Ccc.";
  const guide = {
    id: "g",
    blocks: [{ kind: "text", level: 0, marker: "", sentences: [
      sentence("Aaa.", 0, { suggestion: "A much longer one." }),
      sentence("Bbb.", 5),
      sentence("Ccc.", 10, { suggestion: "C." }),
    ] }],
  } as unknown as Guide;
  const work = { documents: [{ id: "g", title: "", text, original: text }] } as unknown as Work;
  expect(rewriteAll(work, guide).documents[0].text).toBe("A much longer one. Bbb. C.");
});

test("a wrong rule is shown before a wrong label", () => {
  const claim = (kind: string) => ({ kind, verdict: "false" }) as Sentence["claims"][number];
  const label = sentence("a", 0, { claims: [claim("label")] });
  const money = sentence("b", 2, { claims: [claim("money")] });
  const guide = { blocks: [{ sentences: [label, money] }] } as unknown as Guide;
  expect(firstProblem(guide)).toBe(money);
});

test("dates and clocks read in AP style", () => {
  expect(day("2027-01-22", true)).toBe("Friday, Jan. 22");
  expect([clock(3), clock(1), clock(0), clock(-2)]).toEqual([
    "3 business days left", "1 business day left", "due today", "2 business days late"]);
});

test("bold survives, stray asterisks do not break a sentence", () => {
  expect(pieces("Select **Submit**. **").map((p) => p.bold)).toEqual([false, true, false]);
});
