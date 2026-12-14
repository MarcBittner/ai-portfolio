const NEGATIONS = new Set(["not", "no", "never", "none", "n't", "cannot", "didn't", "wasn't", "don't", "won't"]);

const tokens = (s: string): string[] => s.toLowerCase().match(/[a-z']+|\d+(?:[.:,]\d+)*/g) ?? [];
const numbers = (s: string) => tokens(s).filter((t) => /^\d/.test(t)).sort().join(",");
const negations = (s: string) => tokens(s).filter((t) => NEGATIONS.has(t)).length;

export type Kind = "typo" | "substantive";

export function classify(original: string, replacement: string): { kind: Kind; why: string } {
  if (numbers(original) !== numbers(replacement)) return { kind: "substantive", why: "a number, time or date changes" };
  if (negations(original) !== negations(replacement)) return { kind: "substantive", why: "a negation is added or removed" };
  const a = tokens(original);
  const b = tokens(replacement);
  const kept = a.filter((t) => b.includes(t)).length;
  if (kept / Math.max(a.length, b.length) < 0.75) return { kind: "substantive", why: "more than a quarter of the words change" };
  return { kind: "typo", why: "spelling or punctuation only" };
}
