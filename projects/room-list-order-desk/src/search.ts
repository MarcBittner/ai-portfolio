import { Category, Product } from "./catalog";

const SYNONYMS: Record<string, string> = {
  grey: "gray", tiles: "tile", gloss: "glossy", lights: "light", pendants: "pendant", faucets: "faucet", tap: "faucet",
  countertops: "countertop", counter: "countertop", counters: "countertop", hardwood: "wood", planks: "plank", vanities: "vanity",
};
export const tokens = (s: string): string[] =>
  (s.toLowerCase().match(/[a-z0-9]+(?:[.\-][a-z0-9]+)*/g) ?? []).map((t) => SYNONYMS[t] ?? t);

const CATEGORY_HINTS: [Category, RegExp][] = [
  ["vanity", /\bvanit(y|ies)\b(?!\s+(wall\s+)?light)/],
  ["light fixture", /\b(lights?|pendants?|sconces?)\b/],
  ["faucet", /\b(faucets?|tap)\b/],
  ["countertop", /\b(counter ?tops?|counters?|butcher block|slab)\b/],
  ["paint", /\bpaint\b/],
  ["wall tile", /\b(backsplash|subway|zellige|wall tiles?|shower wall)\b/],
  ["floor tile", /\b(floor tiles?|tiles? floor(ing)?)\b/],
  ["wood flooring", /\b(plank|hardwood|wood floor(ing)?|oak floor(ing)?|lvp|vinyl)\b/],
];
export const categoryOf = (text: string): Category | null =>
  CATEGORY_HINTS.find(([, re]) => re.test(text.toLowerCase()))?.[0] ?? null;

export interface Hit { product: Product; score: number; matched: string[] }

/** Inverted index over names and attributes, scored by inverse document frequency. */
export class SearchIndex {
  private postings = new Map<string, Set<string>>();
  private docs = new Map<string, Product>();
  constructor(products: Product[]) {
    for (const p of products) {
      this.docs.set(p.sku, p);
      for (const t of new Set([...tokens(p.name), ...p.attrs])) {
        if (!this.postings.has(t)) this.postings.set(t, new Set());
        this.postings.get(t)!.add(p.sku);
      }
    }
  }
  idf(t: string): number {
    const n = this.postings.get(t)?.size ?? 0;
    return n ? Math.log(1 + this.docs.size / n) : 0;
  }
  search(query: string, category: Category, limit = 5): Hit[] {
    const hits = new Map<string, Hit>();
    for (const t of new Set(tokens(query))) {
      for (const sku of this.postings.get(t) ?? []) {
        const product = this.docs.get(sku)!;
        if (product.category !== category) continue;
        const h = hits.get(sku) ?? { product, score: 0, matched: [] };
        h.score += this.idf(t);
        h.matched.push(t);
        hits.set(sku, h);
      }
    }
    const found = [...hits.values()].sort((a, b) => b.score - a.score || a.product.priceCents - b.product.priceCents);
    const rest = [...this.docs.values()].filter((p) => p.category === category && !hits.has(p.sku)).map((product) => ({ product, score: 0, matched: [] }));
    return [...found, ...rest].slice(0, limit);
  }
}
