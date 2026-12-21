import { Doc } from "./kb";

const STOP = new Set(["the", "a", "an", "of", "to", "is", "and", "in", "it", "that", "for", "on", "do", "does", "what", "how", "why", "can", "i", "me", "my", "you", "are", "be", "or", "with", "as", "at", "by", "this", "so"]);

export function tokens(s: string): string[] {
  return (s.toLowerCase().match(/[a-z0-9]+/g) ?? []).filter((t) => !STOP.has(t)).map(stem);
}

function stem(t: string): string {
  return t.length > 4 ? t.replace(/(ing|ed|es|s)$/, "") : t;
}

export interface Hit { doc: Doc; score: number; matched: number; terms: number }

export function search(query: string, docs: Doc[], k = 3): Hit[] {
  const q = tokens(query);
  const toks = docs.map((d) => tokens(d.title + " " + d.body));
  const avg = toks.reduce((n, t) => n + t.length, 0) / docs.length;
  const k1 = 1.4, b = 0.75;
  const hits = docs.map((doc, i) => {
    let score = 0;
    let matched = 0;
    for (const term of new Set(q)) {
      const df = toks.filter((t) => t.includes(term)).length;
      if (!df) continue;
      const tf = toks[i].filter((t) => t === term).length;
      if (!tf) continue;
      const idf = Math.log(1 + (docs.length - df + 0.5) / (df + 0.5));
      matched++;
      score += idf * ((tf * (k1 + 1)) / (tf + k1 * (1 - b + (b * toks[i].length) / avg)));
    }
    return { doc, score, matched, terms: new Set(q).size };
  });
  return hits.filter((h) => h.score > 0).sort((a, b2) => b2.score - a.score).slice(0, k);
}
