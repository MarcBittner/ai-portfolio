import { createHash } from "node:crypto";
import { SOURCES } from "./universe";

const STOP = new Set(["the", "a", "an", "of", "to", "is", "are", "in", "and", "or", "that", "have", "has", "for", "with", "raised", "companies", "company"]);
const DIM = 256;

export function tokens(text: string): string[] {
  const out: string[] = [];
  for (const w of text.toLowerCase().match(/[a-z0-9]+/g) ?? []) if (!STOP.has(w)) out.push(w.length > 4 && w.endsWith("s") ? w.slice(0, -1) : w);
  return out;
}

export function embed(text: string): Float64Array {
  const v = new Float64Array(DIM);
  for (const t of tokens(text)) {
    const grams = new Set<string>([t]);
    for (let i = 0; i < Math.max(t.length - 2, 1); i++) grams.add(t.slice(i, i + 3));
    for (const g of grams) {
      const h = createHash("md5").update(g).digest().readUInt32BE(0);
      v[h % DIM] += h & 0x80000000 ? 1 : -1;
    }
  }
  const n = Math.sqrt(v.reduce((s, x) => s + x * x, 0)) || 1;
  return v.map((x) => x / n);
}

interface Chunk { source: string; company: string; toks: string[]; vec: Float64Array }
const r = (x: number, d: number) => Math.round(x * 10 ** d) / 10 ** d;

class Index {
  chunks: Chunk[] = [];
  avg = 0;
  idf = new Map<string, number>();
  constructor() {
    for (const s of SOURCES) for (const p of s.paras) this.chunks.push({ source: s.id, company: p.company, toks: tokens(p.text), vec: embed(p.text) });
    const n = this.chunks.length;
    this.avg = this.chunks.reduce((a, c) => a + c.toks.length, 0) / n;
    const df = new Map<string, number>();
    for (const c of this.chunks) for (const t of new Set(c.toks)) df.set(t, (df.get(t) ?? 0) + 1);
    for (const [t, k] of df) this.idf.set(t, Math.log(1 + (n - k + 0.5) / (k + 0.5)));
  }

  scoreByCompany(query: string): Map<string, number> {
    const q = tokens(query);
    const qv = embed(query);
    const bm = this.chunks.map((c) => {
      const tf = new Map<string, number>();
      for (const t of c.toks) tf.set(t, (tf.get(t) ?? 0) + 1);
      let s = 0;
      for (const t of q) {
        const f = tf.get(t) ?? 0;
        if (f) s += ((this.idf.get(t) ?? 0) * f * 2.5) / (f + 1.5 * (0.25 + (0.75 * c.toks.length) / this.avg));
      }
      return s;
    });
    const cos = this.chunks.map((c) => c.vec.reduce((s, x, i) => s + x * qv[i], 0));
    const fused = new Array<number>(this.chunks.length).fill(0);
    for (const scores of [bm, cos]) {
      scores.map((_, i) => i).sort((a, b) => scores[b] - scores[a]).forEach((i, rank) => (fused[i] += 1 / (60 + rank)));
    }
    const best = new Map<string, number>();
    this.chunks.forEach((c, i) => best.set(c.company, Math.max(best.get(c.company) ?? 0, fused[i])));
    const top = Math.max(...best.values(), 1e-9);
    return new Map([...best].map(([k, v]) => [k, r(v / top, 4)]));
  }
}

let idx: Index | null = null;
export const index = () => (idx ??= new Index());
