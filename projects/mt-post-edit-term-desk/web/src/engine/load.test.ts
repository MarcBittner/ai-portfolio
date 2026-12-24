import { expect, it } from "vitest";
import { newLines, openFindings, type Batch } from "./check";
import { openQuestions } from "./ripple";

it("checks a full-size batch in seconds, not minutes: 500 lines against 1,000 terms", () => {
  const word = (n: number) => `${"abcdefghij"[n % 10]}${"lmnoprstuv"[Math.floor(n / 10) % 10]}${"aeiou"[n % 5]}${"bcdfgklmnp"[Math.floor(n / 100) % 10]}er`;
  const entries = Array.from({ length: 1000 }, (_, n) => ({
    id: String(n), term: `${word(n)}ing`, reading: "", clues: [], avoid: [], options: [], approved: { base: `${word(n)}ung` },
  }));
  const lines = newLines(Array.from({ length: 500 }, (_, n) => [
    `The ${word(n)}ing and the ${word(n + 400)}ing took ${n} days.`, `Die ${word(n)}ung und die ${word(n + 400)}ung dauerten ${n} Tage.`]));
  const b: Batch = { locale: "de-DE", entries, decisions: {}, lines };
  const from = performance.now();
  const open = lines.map((_, i) => openFindings(b, i).length);
  openQuestions(b);
  const took = performance.now() - from;
  expect(open.filter(Boolean)).toEqual([]);
  expect(took).toBeLessThan(10_000);
}, 30_000);
