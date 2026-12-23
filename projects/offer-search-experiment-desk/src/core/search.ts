import { offers, searchLog, shoppers, type Offer, type Shopper } from "./catalog.js";

export type Variant = "A" | "B";
export type Hit = { offer: Offer; score: number; keyword: number; meaning: number; boost: number };

const stop = new Set(["a", "and", "the", "for", "that", "your", "you", "of", "in", "on", "to", "with", "from", "while"]);
export const tokens = (text: string): string[] =>
  (text.toLowerCase().match(/[a-z]+/g) ?? []).filter((w) => !stop.has(w)).map((w) => (w.length > 3 ? w.replace(/s$/, "") : w));

const text = (x: Offer) => tokens(`${x.title} ${x.title} ${x.description}`);
const docs = offers.map(text);
const avgLength = docs.reduce((n, d) => n + d.length, 0) / docs.length;
const df = new Map<string, number>();
for (const d of docs) for (const w of new Set(d)) df.set(w, (df.get(w) ?? 0) + 1);
const idf = (w: string) => Math.log(1 + (docs.length - (df.get(w) ?? 0) + 0.5) / ((df.get(w) ?? 0) + 0.5));

function bm25(query: string[], doc: string[]): number {
  let total = 0;
  for (const w of query) {
    const tf = doc.filter((x) => x === w).length;
    if (tf) total += (idf(w) * tf * 2.2) / (tf + 1.2 * (0.25 + 0.75 * (doc.length / avgLength)));
  }
  return total;
}

/* One dimension per offer: a word points at the offers it describes or that shoppers bought after typing it. */
const wordVectors = new Map<string, number[]>();
const addWord = (word: string, at: number, weight: number) => {
  const v = wordVectors.get(word) ?? new Array<number>(offers.length).fill(0);
  v[at] += weight;
  wordVectors.set(word, v);
};
docs.forEach((d, i) => new Set(d).forEach((w) => addWord(w, i, 1)));
for (const [query, id] of searchLog) {
  const at = offers.findIndex((x) => x.id === id);
  for (const w of tokens(query)) addWord(w, at, 2);
}

const unit = (v: number[]) => {
  const n = Math.hypot(...v);
  return n ? v.map((x) => x / n) : v;
};
function embed(words: string[]): number[] {
  const sum = new Array<number>(offers.length).fill(0);
  for (const w of words) unit(wordVectors.get(w) ?? []).forEach((x, i) => (sum[i] += x * idf(w)));
  return unit(sum);
}
const dot = (a: number[], b: number[]) => a.reduce((n, x, i) => n + x * b[i], 0);

/* An offer's vector is itself plus the offers that share its words. */
const offerVectors = docs.map((d, i) => {
  const v = embed(d).map((x) => x * 0.6);
  v[i] += 1;
  return unit(v);
});

export function search(query: string, shopperId: Shopper["id"], variant: Variant, limit = 6): Hit[] {
  const words = tokens(query);
  if (!words.length) return [];
  const shopper = shoppers.find((s) => s.id === shopperId) ?? shoppers[0];
  const keyword = docs.map((d) => bm25(words, d));
  const top = Math.max(...keyword, 1e-9);
  const q = embed(words);
  return offers
    .map((offer, i) => {
      const k = keyword[i] / top;
      const m = variant === "B" ? dot(q, offerVectors[i]) : 0;
      const relevant = k > 0 || m > 0.12;
      const boost = variant === "B" && relevant ? 0.25 * (shopper.affinity[offer.category] ?? 0) : 0;
      const score = variant === "A" ? k : 0.5 * k + 0.5 * m + boost;
      return { offer, score: relevant ? score : 0, keyword: k, meaning: m, boost };
    })
    .filter((h) => h.score > 0)
    .sort((a, b) => b.score - a.score || a.offer.id.localeCompare(b.offer.id))
    .slice(0, limit);
}
