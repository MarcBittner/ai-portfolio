import type { Finding, Settings, State } from "./types";

export const STATE: Record<State, { name: string; means: string }> = {
  solo: { name: "Signs off alone", means: "You read about 1 in 5." },
  paired: { name: "Paired", means: "Half the pieces get a second read." },
  hold: { name: "Hold", means: "You read every piece." },
  unproven: { name: "Unproven", means: "Not enough evidence. You read every piece." },
  empty: { name: "No work", means: "" },
};

export const hours = (minutes: number) => `${+(minutes / 60).toFixed(2)} h`;

/** Splits a text into plain and quoted parts. Line breaks and spaces in a quote may differ from the text. */
export function mark(text: string, quotes: string[]): { text: string; hit: number }[] {
  const spans = quotes
    .map((q, hit) => {
      const words = q.trim().split(/\s+/).filter(Boolean).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
      const m = words.length ? new RegExp(words.join("\\s+")).exec(text) : null;
      return m && { from: m.index, to: m.index + m[0].length, hit };
    })
    .filter((s) => s !== null)
    .sort((a, b) => a.from - b.from || b.to - a.to);
  const out: { text: string; hit: number }[] = [];
  let at = 0;
  for (const s of spans) {
    if (s.from < at) continue;
    if (s.from > at) out.push({ text: text.slice(at, s.from), hit: -1 });
    out.push({ text: text.slice(s.from, s.to), hit: s.hit });
    at = s.to;
  }
  if (at < text.length) out.push({ text: text.slice(at), hit: -1 });
  return out;
}

export type Verdicts = Record<number, boolean | undefined>;

/** The flags of one read: the findings a person kept, plus the flaws they ticked themselves. */
export function keptFlags(findings: Finding[], verdicts: Verdicts, own: string[]): string[] {
  return [...new Set([...findings.filter((_, i) => verdicts[i]).map((f) => f.criterion), ...own])].sort();
}

export const undecided = (findings: Finding[], verdicts: Verdicts) =>
  findings.filter((_, i) => verdicts[i] === undefined).length;

/** Coaching hours are part of the week, so they shrink with it. */
export function adjust(s: Settings, change: Partial<Settings>): Settings {
  const next = { ...s, ...change };
  return { ...next, coaching_hours: Math.min(next.coaching_hours, next.hours) };
}
