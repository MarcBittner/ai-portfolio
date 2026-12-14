import type { Doc } from "./corpus";

const STOP = new Set(["the", "a", "an", "of", "to", "how", "and", "in", "is", "was", "for", "on", "with"]);

export const tokens = (s: string) =>
  (s.toLowerCase().match(/[a-z0-9$]+/g) ?? []).filter((t) => !STOP.has(t));

export interface Hit { doc: Doc; score: number }

/** BM25 over the documents fetched for this run. */
export function bm25(query: string, docs: Doc[], k = 6): Hit[] {
  const k1 = 1.4, b = 0.75;
  const toks = docs.map((d) => tokens(d.text));
  const avg = toks.reduce((n, t) => n + t.length, 0) / Math.max(1, toks.length);
  const q = [...new Set(tokens(query))];
  const df = (t: string) => toks.filter((x) => x.includes(t)).length;
  return docs
    .map((doc, i) => {
      let score = 0;
      for (const t of q) {
        const f = toks[i].filter((x) => x === t).length;
        if (!f) continue;
        const n = df(t);
        const idf = Math.log(1 + (docs.length - n + 0.5) / (n + 0.5));
        score += (idf * f * (k1 + 1)) / (f + k1 * (1 - b + (b * toks[i].length) / avg));
      }
      return { doc, score };
    })
    .filter((h) => h.score > 0)
    .sort((a, c) => c.score - a.score || a.doc.id.localeCompare(c.doc.id))
    .slice(0, k);
}
