import type { Question } from "./parse";
import { contentWords } from "./words";

/** How a student who has not opened the lesson can still choose. Each gives the chance of hitting the key, per question. */
export type ShortcutId = "longest" | "letter" | "echo" | "absolute" | "testwise" | "blind";
export interface Shortcut { id: ShortcutId; name: string; how: string; perQuestion: number[]; picks: number[][]; expected: number; chance: number }

const ABSOLUTE = /\b(always|never|only|all|none|every|everyone|everything|nobody ever)\b/i;
const ABOVE = /\b(all|both|none) of (the above|these)\b/i;
/** An option looks longest when no other comes within a fifth of its length. */
const NEAR = 0.8;

const everyOption = (q: Question) => q.options.map((_, i) => i);

function longestOf(q: Question, among: number[]): number[] {
  const top = Math.max(...among.map((i) => q.options[i].length));
  return among.filter((i) => q.options[i].length >= top * NEAR);
}

function withoutAbsolutes(q: Question): number[] {
  const left = everyOption(q).filter((i) => ABOVE.test(q.options[i]) || !ABSOLUTE.test(q.options[i]));
  return left.length ? left : everyOption(q);
}

export function echoPicks(q: Question): number[] {
  const stem = contentWords(q.stem);
  const hits = q.options.map((o) => [...contentWords(o)].filter((w) => stem.has(w)).length);
  const top = Math.max(...hits);
  return everyOption(q).filter((i) => hits[i] === top);
}

export const longestPicks = (q: Question) => longestOf(q, everyOption(q));
export const absolutePicks = withoutAbsolutes;

function testwisePicks(q: Question): number[] {
  const above = everyOption(q).filter((i) => /\b(all|both) of (the above|these)\b/i.test(q.options[i]));
  return above.length ? above : longestOf(q, withoutAbsolutes(q));
}

/** The exact chance of `need` or more hits, with independent questions, at least once in `tries`. */
export function passChance(perQuestion: number[], need: number, tries: number): number {
  let dist = [1];
  for (const p of perQuestion) {
    const next = Array(dist.length + 1).fill(0);
    dist.forEach((d, k) => { next[k] += d * (1 - p); next[k + 1] += d * p; });
    dist = next;
  }
  const once = Math.min(1, dist.slice(need).reduce((a, b) => a + b, 0));
  return 1 - (1 - once) ** tries;
}

export function shortcuts(questions: Question[], need: number, tries: number): Shortcut[] {
  const counts = new Map<number, number>();
  for (const q of questions) if (q.answer >= 0) counts.set(q.answer, (counts.get(q.answer) ?? 0) + 1);
  const letter = [...counts].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0]?.[0] ?? 0;
  const ways: [ShortcutId, string, string, (q: Question) => number[]][] = [
    ["longest", "Picks the longest answer", "Ties within a fifth of the length count as a guess among them.", longestPicks],
    ["testwise", "Knows the test tricks", "Takes “all of the above”, else drops absolute words and picks the longest left.", testwisePicks],
    ["absolute", "Drops always, never, only", "Guesses among the answers without an absolute word.", withoutAbsolutes],
    ["echo", "Matches words", "Picks the answer that repeats the most words of the question.", echoPicks],
    ["letter", `Picks ${"ABCDEFGH"[letter]} every time`, "The letter that is the key most often, the worst case.", (q) => (letter < q.options.length ? [letter] : everyOption(q))],
    ["blind", "Guesses blind", "Any answer, by luck.", everyOption],
  ];
  return ways.map(([id, name, how, pick]) => {
    const picks = questions.map(pick);
    const perQuestion = questions.map((q, i) => (q.answer >= 0 && picks[i].includes(q.answer) ? 1 / picks[i].length : 0));
    return { id, name, how, picks, perQuestion, expected: perQuestion.reduce((a, b) => a + b, 0), chance: passChance(perQuestion, need, tries) };
  });
}
