import { numbers } from "./numbering";
import type { Clause, Doc } from "./types";

const plain = (c: Clause) => `${c.heading} ${c.text}`.replace(/⟦[\w-]+⟧/g, "#").replace(/\s+/g, " ").trim();
const words = (s: string) => s.toLowerCase().match(/[\p{L}\p{N}#]+/gu) ?? [];

function likeness(a: string[], b: string[]): number {
  if (!a.length || !b.length) return 0;
  const left = new Map<string, number>();
  for (const w of a) left.set(w, (left.get(w) ?? 0) + 1);
  let shared = 0;
  for (const w of b) {
    const n = left.get(w) ?? 0;
    if (n) shared++, left.set(w, n - 1);
  }
  return (2 * shared) / (a.length + b.length);
}

/** Gives the clauses of a later version the ids of the clauses they grew out of: same words first, then the most alike. */
export function align(base: Doc, later: Doc): Doc {
  const id = new Map<string, string>();
  const free = new Set(base);
  const waiting: Clause[] = [];
  for (const c of later) {
    const same = [...free].find((b) => b.depth === c.depth && plain(b) === plain(c));
    if (same) id.set(c.id, same.id), free.delete(same);
    else waiting.push(c);
  }
  // Boilerplate clauses can be nearly identical, so their place counts a little: the last part of the number
  // ("2" in 4.2) survives a clause put in further up, and between equals the nearer one wins.
  const place = new Map<Clause, { share: number; last: string | undefined }>();
  for (const d of [base, later]) d.forEach((c, i) => place.set(c, { share: i / d.length, last: numbers(d).get(c.id)?.split(".").pop() }));
  const near = (x: Clause, y: Clause) => {
    const [p, q] = [place.get(x)!, place.get(y)!];
    return (p.last === q.last ? 0.06 : 0) - Math.abs(p.share - q.share) * 0.1;
  };
  const pairs: { c: Clause; b: Clause; s: number }[] = [];
  const freeWords = [...free].map((b) => ({ b, w: words(plain(b)) }));
  for (const c of waiting) {
    const w = words(plain(c));
    for (const f of freeWords) {
      const s = f.b.depth === c.depth ? likeness(f.w, w) : 0;
      if (s >= 0.55) pairs.push({ c, b: f.b, s: s + near(c, f.b) });
    }
  }
  for (const { c, b } of pairs.sort((x, y) => y.s - x.s)) if (!id.has(c.id) && free.has(b)) id.set(c.id, b.id), free.delete(b);
  const final = (x: string) => id.get(x) ?? `new-${x}`;
  return later.map((c) => ({ ...c, id: final(c.id), text: c.text.replace(/⟦([\w-]+)⟧/g, (_, x) => `⟦${final(x)}⟧`) }));
}
