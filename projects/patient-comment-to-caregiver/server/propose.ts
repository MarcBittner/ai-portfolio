import type { Answer } from "./check.js";
import { findPeople, type Caregiver, type Visit } from "./people.js";
import { CONCERN, praise, SAFETY, straight } from "./words.js";

export type Span = { start: number; end: number };

/** Sentences with their positions. "Dr." and "Mrs." do not end one. */
export function sentences(text: string, from = 0, to = text.length): Span[] {
  const out: Span[] = [];
  const push = (a: number, b: number) => {
    while (a < b && /\s/.test(text[a])) a++;
    while (b > a && /\s/.test(text[b - 1])) b--;
    if (/[\p{L}\p{N}]/u.test(text.slice(a, b))) out.push({ start: a, end: b });
  };
  let start = from;
  for (let i = from; i < to; i++) {
    const line = text[i] === "\n";
    const stop = /[.!?…]/.test(text[i]) && (i + 1 >= to || /\s/.test(text[i + 1])) && !/\b(Dr|Mr|Mrs|Ms|St)\.$/.test(text.slice(Math.max(from, i - 4), i + 1));
    if (line || stop) {
      push(start, i + 1);
      start = i + 1;
    }
  }
  push(start, to);
  return out;
}

export function kindOf(said: string): "thanks" | "concern" | "safety" | "other" {
  const text = straight(said);
  if (SAFETY.test(text)) return "safety";
  const p = praise(text);
  if (CONCERN.test(text) || (p.denied && !p.found)) return "concern";
  return p.found ? "thanks" : "other";
}

/** The answer without a model: one piece a sentence, cut at "but" when both halves say something different. */
export function proposeByRules(text: string, visit: Visit, people: Caregiver[]): Answer {
  const out: Answer = [];
  let before: string[] | null = null;
  for (const s of sentences(text)) {
    const cut = /,?\s+(?=but\s)/i.exec(text.slice(s.start, s.end));
    const at = cut ? s.start + cut.index + cut[0].length : 0;
    const halves: Span[] = cut && kindOf(text.slice(s.start, at)) !== kindOf(text.slice(at, s.end))
      ? [{ start: s.start, end: s.start + cut.index + cut[0].trimEnd().length }, { start: at, end: s.end }]
      : [s];
    for (const h of halves) {
      const quote = text.slice(h.start, h.end);
      const who = findPeople(quote, visit, people, before);
      before = who.clear ? who.ids : null;
      out.push({ quote, kind: kindOf(quote), caregiverIds: kindOf(quote) === "thanks" ? who.ids : [] });
    }
  }
  return out;
}
