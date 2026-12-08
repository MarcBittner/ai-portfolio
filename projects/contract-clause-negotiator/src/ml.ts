import { CATEGORIES } from "./categories.ts";

export interface Row { t: string; y: number[]; d?: number }
export interface Model {
  vocab: Record<string, number>;
  idf: number[];
  weights: number[][];
  bias: number[];
  threshold: number[];
  bmThreshold: number[];
  avgLen: number;
}
export interface Scores { precision: number; recall: number; support: number }
export interface EvalReport {
  testContracts: number;
  testClauses: number;
  rows: { category: string; keyword: Scores; bm25: Scores; model: Scores }[];
  macro: { keyword: Scores; bm25: Scores; model: Scores };
}

export const words = (s: string): string[] => s.toLowerCase().match(/[a-z][a-z'-]+/g) ?? [];
const terms = (s: string) => {
  const w = words(s);
  return w.concat(w.slice(1).map((x, i) => `${w[i]} ${x}`));
};

type Vec = [number, number][];

export function vectorize(text: string, m: Pick<Model, "vocab" | "idf">): Vec {
  const tf = new Map<number, number>();
  for (const t of terms(text)) {
    const i = m.vocab[t];
    if (i !== undefined) tf.set(i, (tf.get(i) ?? 0) + 1);
  }
  const v: Vec = [...tf].map(([i, n]) => [i, (1 + Math.log(n)) * m.idf[i]]);
  const norm = Math.hypot(...v.map((x) => x[1])) || 1;
  return v.map(([i, x]) => [i, x / norm]);
}

const sigmoid = (z: number) => 1 / (1 + Math.exp(-z));

export function probabilities(text: string, m: Model): number[] {
  const v = vectorize(text, m);
  return m.weights.map((w, k) => sigmoid(v.reduce((s, [i, x]) => s + w[i] * x, m.bias[k])));
}

export function bm25(text: string, query: string, m: Pick<Model, "vocab" | "idf" | "avgLen">): number {
  const doc = words(text);
  let score = 0;
  for (const q of new Set(words(query))) {
    const i = m.vocab[q];
    if (i === undefined) continue;
    const tf = doc.filter((w) => w === q).length;
    score += (m.idf[i] * tf * 2.2) / (tf + 1.2 * (0.25 + (0.75 * doc.length) / m.avgLen));
  }
  return score;
}

// F2: a missed risk clause costs a reviewer more than an extra one to read
function bestThreshold(scores: number[], truth: boolean[]): number {
  const ranked = scores.map((s, i) => [s, truth[i]] as const).sort((a, b) => b[0] - a[0]);
  const positives = truth.filter(Boolean).length;
  let tp = 0, best = 0, at = ranked[0]?.[0] ?? 0;
  ranked.forEach(([s, y], i) => {
    if (y) tp++;
    const f2 = (5 * tp) / (4 * positives + i + 1);
    if (f2 > best) { best = f2; at = s; }
  });
  return at;
}

export function train(rows: Row[], epochs = 12): Model {
  const dev = rows.filter((r) => (r.d ?? 0) % 6 === 0);
  const fit = rows.filter((r) => (r.d ?? 0) % 6 !== 0);
  const df = new Map<string, number>();
  for (const r of fit) for (const t of new Set(terms(r.t))) df.set(t, (df.get(t) ?? 0) + 1);
  const kept = [...df].filter(([, n]) => n >= 4).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).slice(0, 20000);
  const vocab: Record<string, number> = Object.assign(Object.create(null), Object.fromEntries(kept.map(([t], i) => [t, i])));
  const idf = kept.map(([, n]) => Math.log(1 + fit.length / n));
  const avgLen = fit.reduce((s, r) => s + words(r.t).length, 0) / fit.length;
  const base = { vocab, idf, avgLen };
  const X = fit.map((r) => vectorize(r.t, base));

  const weights: number[][] = [], bias: number[] = [];
  CATEGORIES.forEach((_, k) => {
    const w = new Float64Array(kept.length);
    let b = 0;
    const pos = fit.filter((r) => r.y.includes(k)).length || 1;
    const boost = Math.min(8, Math.sqrt((fit.length - pos) / pos));
    let seed = 11 + k;
    const order = fit.map((_, i) => i);
    for (let e = 0; e < epochs; e++) {
      for (let i = order.length - 1; i > 0; i--) {
        seed = (seed * 48271) % 2147483647;
        const j = seed % (i + 1);
        [order[i], order[j]] = [order[j], order[i]];
      }
      const lr = 2 / (1 + e);
      for (const n of order) {
        const y = fit[n].y.includes(k) ? 1 : 0;
        let z = b;
        for (const [i, x] of X[n]) z += w[i] * x;
        const g = lr * (y - sigmoid(z)) * (y ? boost : 1);
        b += g * 0.1;
        for (const [i, x] of X[n]) w[i] += g * x;
      }
    }
    weights.push(Array.from(w, (x) => Math.round(x * 1e4) / 1e4));
    bias.push(b);
  });

  const model: Model = { ...base, weights, bias, threshold: [], bmThreshold: [] };
  const devP = dev.map((r) => probabilities(r.t, model));
  CATEGORIES.forEach((c, k) => {
    const truth = dev.map((r) => r.y.includes(k));
    model.threshold.push(bestThreshold(devP.map((p) => p[k]), truth));
    model.bmThreshold.push(bestThreshold(dev.map((r) => bm25(r.t, c.query, model)), truth));
  });
  return model;
}

function score(pred: boolean[], truth: boolean[]): Scores {
  const tp = pred.filter((p, i) => p && truth[i]).length;
  const said = pred.filter(Boolean).length;
  const support = truth.filter(Boolean).length;
  return { precision: said ? tp / said : 0, recall: support ? tp / support : 0, support };
}

export function evaluate(docs: Row[][], m: Model): EvalReport {
  const rows = docs.flat();
  const probs = rows.map((r) => probabilities(r.t, m));
  const table = CATEGORIES.map((c, k) => {
    const truth = rows.map((r) => r.y.includes(k));
    return {
      category: c.label,
      keyword: score(rows.map((r) => c.keywords.test(r.t)), truth),
      bm25: score(rows.map((r) => bm25(r.t, c.query, m) >= m.bmThreshold[k]), truth),
      model: score(probs.map((p) => p[k] >= m.threshold[k]), truth),
    };
  });
  const mean = (key: "keyword" | "bm25" | "model"): Scores => ({
    precision: table.reduce((s, r) => s + r[key].precision, 0) / table.length,
    recall: table.reduce((s, r) => s + r[key].recall, 0) / table.length,
    support: table.reduce((s, r) => s + r[key].support, 0),
  });
  return { testContracts: docs.length, testClauses: rows.length, rows: table, macro: { keyword: mean("keyword"), bm25: mean("bm25"), model: mean("model") } };
}
