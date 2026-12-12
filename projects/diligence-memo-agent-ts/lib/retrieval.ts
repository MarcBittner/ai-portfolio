import { createHash } from "node:crypto";
import type { RawDoc } from "./corpus";
import { repair, type PageInfo } from "./ocr";
import { redact } from "./redact";

const STOP = new Set([
  "the", "a", "an", "of", "to", "is", "are", "in", "and", "or", "what", "how", "does", "do",
  "for", "per", "this", "that", "it", "on", "be", "by", "with", "as", "at", "has", "have",
]);
const DIM = 256;

export function tokens(text: string): string[] {
  const out: string[] = [];
  for (const w of text.toLowerCase().match(/[a-z0-9]+/g) ?? []) {
    if (!STOP.has(w)) out.push(w.length > 4 && w.endsWith("s") ? w.slice(0, -1) : w);
  }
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
  let n = 0;
  for (const x of v) n += x * x;
  n = Math.sqrt(n) || 1;
  return v.map((x) => x / n);
}

export function classify(title: string): string {
  const t = title.toLowerCase();
  if (t.includes("amendment")) return "lease_amendment";
  const table: [string, string][] = [
    ["ground lease", "ground_lease"],
    ["interconnection", "interconnection"],
    ["power purchase", "ppa"],
    ["permit", "permit"],
    ["title", "title"],
  ];
  for (const [key, name] of table) if (t.includes(key)) return name;
  return "correspondence";
}

export interface Chunk {
  doc: string;
  page: number;
  start: number;
  end: number;
  text: string;
  heading: string;
  dtype: string;
  toks: string[];
  vec: Float64Array;
}
export interface Page {
  text: string;
  info: PageInfo;
  redactions: Record<string, number>;
}
export interface Doc {
  id: string;
  file: string;
  title: string;
  date: string;
  dtype: string;
  pages: Page[];
}
export interface Hit {
  chunk: Chunk;
  score: number;
  bm25: number;
  cos: number;
}

const HEADING = /^\s*((?:Condition\s+)?\d+[.)]?\s+[A-Z][A-Za-z -]{2,30}\.|[A-Z]\.|Schedule [A-Z\-I]+\.)/;
const r = (x: number, d: number) => Math.round(x * 10 ** d) / 10 ** d;

export class Index {
  docs = new Map<string, Doc>();
  chunks: Chunk[] = [];
  avg = 0;
  idf = new Map<string, number>();

  constructor(bundle: RawDoc[], ocrRepair = true) {
    for (const d of bundle) {
      const pages: Page[] = d.pages.map((raw) => {
        const rep = repair(raw, ocrRepair);
        const red = redact(rep.text);
        return { text: red.text, info: rep.info, redactions: red.counts };
      });
      const doc: Doc = { id: d.id, file: d.file, title: d.title, date: d.date, dtype: classify(d.title), pages };
      this.docs.set(d.id, doc);
      pages.forEach((pg, i) => this.chunk(doc, i + 1, pg.text));
    }
    const n = this.chunks.length;
    this.avg = this.chunks.reduce((s, c) => s + c.toks.length, 0) / Math.max(n, 1);
    const df = new Map<string, number>();
    for (const c of this.chunks) for (const t of new Set(c.toks)) df.set(t, (df.get(t) ?? 0) + 1);
    for (const [t, k] of df) this.idf.set(t, Math.log(1 + (n - k + 0.5) / (k + 0.5)));
  }

  private chunk(doc: Doc, page: number, text: string): void {
    let pos = 0;
    for (const para of text.split(/\n\s*\n/)) {
      const i = text.indexOf(para, pos);
      pos = i + para.length;
      if (!para.trim()) continue;
      const m = HEADING.exec(para);
      this.chunks.push({
        doc: doc.id,
        page,
        start: i,
        end: i + para.length,
        text: para,
        heading: m ? m[1].trim() : "",
        dtype: doc.dtype,
        toks: tokens(`${para} ${doc.title}`),
        vec: embed(`${para} ${doc.title}`),
      });
    }
  }

  search(query: string, dtypes: readonly string[] | null = null, k = 6): Hit[] {
    const q = tokens(query);
    const qv = embed(query);
    const pool = this.chunks.filter((c) => !dtypes || dtypes.includes(c.dtype));
    const bm = pool.map((c) => {
      const tf = new Map<string, number>();
      for (const t of c.toks) tf.set(t, (tf.get(t) ?? 0) + 1);
      let s = 0;
      for (const t of q) {
        const f = tf.get(t) ?? 0;
        if (f) s += ((this.idf.get(t) ?? 0) * f * 2.5) / (f + 1.5 * (0.25 + (0.75 * c.toks.length) / this.avg));
      }
      return s;
    });
    const cos = pool.map((c) => {
      let s = 0;
      for (let i = 0; i < DIM; i++) s += qv[i] * c.vec[i];
      return s;
    });
    const fused = new Array<number>(pool.length).fill(0);
    for (const scores of [bm, cos]) {
      const order = pool.map((_, i) => i).sort((a, b) => scores[b] - scores[a]);
      order.forEach((i, rank) => (fused[i] += 1 / (60 + rank)));
    }
    return pool
      .map((_, i) => i)
      .sort((a, b) => fused[b] - fused[a])
      .slice(0, k)
      .map((i) => ({ chunk: pool[i], score: r(fused[i], 5), bm25: r(bm[i], 3), cos: r(cos[i], 3) }));
  }
}
