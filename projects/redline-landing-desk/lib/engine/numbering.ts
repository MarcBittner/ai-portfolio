import type { Clause, Doc } from "./types";

const cache = new WeakMap<Doc, Map<string, string>>();

/** Clause id -> number for this version. Unnumbered clauses map to "". */
export function numbers(doc: Doc): Map<string, string> {
  const hit = cache.get(doc);
  if (hit) return hit;
  const counters: number[] = [];
  const out = new Map<string, string>();
  for (const c of doc) {
    if (c.depth === 0) {
      out.set(c.id, "");
      continue;
    }
    counters.length = Math.min(counters.length, c.depth);
    while (counters.length < c.depth) counters.push(0);
    counters[c.depth - 1]++;
    out.set(c.id, counters.join("."));
  }
  cache.set(doc, out);
  return out;
}

export function idsByNumber(doc: Doc): Map<string, string> {
  return new Map([...numbers(doc)].filter(([, n]) => n).map(([id, n]) => [n, id]));
}

/** Index just past a clause and everything numbered under it. */
export function subtreeEnd(doc: Doc, at: number): number {
  let i = at + 1;
  while (i < doc.length && doc[i].depth > doc[at].depth && doc[at].depth > 0) i++;
  return i;
}

export const find = (doc: Doc, id: string): Clause | undefined => doc.find((c) => c.id === id);
