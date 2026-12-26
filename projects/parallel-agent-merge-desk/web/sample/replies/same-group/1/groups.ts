import type { Visitor } from "./types";

function hash(text: string): number {
  let h = 2166136261;
  for (const c of text) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0;
  return h >>> 7;
}

// Which side of a test a visitor is on. The same visitor must always get the same answer.
export function groupFor(test: string, who: Visitor): "A" | "B" {
  const key = who.browserId || who.accountId;
  return hash(test + ":" + key) % 2 === 0 ? "A" : "B";
}
