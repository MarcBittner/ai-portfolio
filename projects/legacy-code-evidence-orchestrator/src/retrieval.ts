import type { Chunk, CodeModel } from "./model.ts";
import { tokenize } from "./model.ts";

export const STOPWORDS = new Set([
  "a", "an", "the", "and", "or", "but", "if", "then", "else", "when", "where", "what", "which", "who", "whom",
  "how", "why", "is", "are", "was", "were", "be", "been", "being", "do", "does", "did", "can", "could", "will",
  "would", "should", "may", "might", "must", "shall", "not", "no", "yes", "to", "of", "in", "on", "at", "by",
  "for", "from", "with", "without", "into", "onto", "about", "as", "it", "its", "this", "that", "these", "those",
  "there", "here", "we", "our", "you", "your", "they", "their", "i", "me", "my", "us", "out", "up", "down",
  "happens", "happen", "calculated", "calculate", "computed", "compute", "decides", "decide", "determines",
  "determined", "used", "uses", "use", "change", "changes", "changed", "else", "affect", "affected", "affects",
  "impact", "impacts", "breaks", "break", "depends", "depend", "downstream", "callers", "caller", "called",
  "calls", "what's", "policy", "policies", "rule", "rules", "claim", "claims", "file", "files", "code", "line",
  "lines", "method", "class", "system", "legacy", "public", "return", "returns", "should", "every", "each",
]);

const EXPANSIONS: [RegExp, string[]][] = [
  [/prior[\s-]+auth(?:oriz\w*)?/i, ["priorauth", "auth"]],
  [/out[\s-]+of[\s-]+network/i, ["network", "applynetworkpenalty", "innetwork"]],
  [/times?\s+out|timed\s+out|timeout/i, ["timeout", "eligibilitytimeoutexception", "maxretries"]],
  [/\bfees?\b|fee\s+schedule/i, ["fee", "feeschedule", "feecents"]],
  [/\bcovered\b|\bcover\b|excluded/i, ["excluded", "isexcluded"]],
  [/deductible/i, ["deductible", "deductibleledger"]],
  [/\bresets?\b|resetting\b/i, ["reset", "resetdeductible"]],
  [/policy\s+year\s+boundary/i, ["policyyearboundary"]],
  [/eligibility/i, ["eligibility", "eligibilityclient", "checkcoverage"]],
  [/\bservice\b/i, ["service", "callremote"]],
];

export function stem(term: string): string {
  if (term.length > 4 && term.endsWith("ies")) return term.slice(0, -3) + "y";
  if (term.length > 3 && term.endsWith("s") && !term.endsWith("ss")) return term.slice(0, -1);
  return term;
}

export function queryTerms(question: string): string[] {
  const terms = new Set<string>();
  for (const t of tokenize(question)) {
    if (STOPWORDS.has(t) || t.length < 2) continue;
    terms.add(stem(t));
  }
  for (const [re, extra] of EXPANSIONS) {
    if (re.test(question)) for (const e of extra) terms.add(e);
  }
  return [...terms].filter((t) => !STOPWORDS.has(t));
}

export function termInChunk(term: string, chunk: Chunk): boolean {
  if (term.length < 2) return false;
  if (chunk.tokens.includes(term)) return true;
  if (term.length >= 4) {
    if (chunk.text.toLowerCase().includes(term)) return true;
    for (const tok of chunk.tokens) if (tok.length >= 5 && tok.startsWith(term)) return true;
  }
  return false;
}

export interface ScoredChunk {
  chunk: Chunk;
  score: number;
  bm25: number;
  symbol: number;
  graph: number;
  matchedTerms: string[];
}

export interface RetrievalResult {
  terms: string[];
  hits: ScoredChunk[];
  indexSize: number;
}

function graphNeighbours(model: CodeModel, symbol: string): Set<string> {
  const out = new Set<string>();
  for (const c of model.callers.get(symbol) ?? []) out.add(c.caller);
  for (const c of model.callees.get(symbol) ?? []) out.add(c.name);
  return out;
}

export function hybridRetrieve(
  model: CodeModel,
  question: string,
  opts: { intent?: string; rerank?: boolean } = {},
): RetrievalResult {
  const terms = queryTerms(question);
  const chunks = model.chunks;
  const N = chunks.length;
  const avgdl = chunks.reduce((n, c) => n + c.tokens.length, 0) / Math.max(1, N);

  const docFreq = new Map<string, number>();
  for (const c of chunks) {
    for (const t of terms) if (termInChunk(t, c)) docFreq.set(t, (docFreq.get(t) ?? 0) + 1);
  }

  const raw: { chunk: Chunk; bm25: number; symbol: number; graph: number; matchedTerms: string[] }[] = [];
  for (const c of chunks) {
    const matched = terms.filter((t) => termInChunk(t, c));
    if (matched.length === 0) continue;
    const tf = new Map<string, number>();
    for (const tok of c.tokens) tf.set(tok, (tf.get(tok) ?? 0) + 1);
    let bm25 = 0;
    for (const t of matched) {
      const f = tf.get(t) ?? (c.joined.includes(t) ? 1 : 0);
      if (f === 0) continue;
      const df = docFreq.get(t) ?? 1;
      const idf = Math.log(1 + (N - df + 0.5) / (df + 0.5));
      bm25 += (idf * f * 2.2) / (f + 1.2 * (1 - 0.75 + 0.75 * (c.tokens.length / Math.max(1, avgdl))));
    }
    const symbolName = c.symbol.toLowerCase();
    const symHit = terms.some((t) => symbolName === t || (t.length >= 4 && symbolName.includes(t)) || (symbolName.length >= 4 && t.includes(symbolName)));
    const symbol = symHit ? 1 : 0;
    raw.push({ chunk: c, bm25, symbol, graph: 0, matchedTerms: matched });
  }

  const maxBm25 = raw.reduce((m, r) => Math.max(m, r.bm25), 0) || 1;
  raw.sort((a, b) => b.bm25 + (b.symbol ? 0.3 : 0) - (a.bm25 + (a.symbol ? 0.3 : 0)) || a.chunk.file.localeCompare(b.chunk.file) || a.chunk.startLine - b.chunk.startLine);

  if (opts.intent === "impact" && raw.length > 0) {
    const top = raw[0].chunk.symbol;
    const neighbours = graphNeighbours(model, top);
    for (const r of raw) {
      if (neighbours.has(r.chunk.symbol) || neighbours.has(r.chunk.className)) r.graph = 1;
    }
  }

  const rerank = opts.rerank !== false;
  const scored: ScoredChunk[] = raw.map((r) => {
    const coverage = r.matchedTerms.length / Math.max(1, terms.length);
    const score = rerank
      ? 0.6 * (r.bm25 / maxBm25) + 0.22 * r.symbol + 0.12 * r.graph + 0.06 * coverage
      : 0.9 * (r.bm25 / maxBm25) + 0.1 * coverage;
    return { chunk: r.chunk, score: Number(score.toFixed(4)), bm25: Number(r.bm25.toFixed(4)), symbol: r.symbol, graph: r.graph, matchedTerms: r.matchedTerms };
  });
  scored.sort((a, b) => b.score - a.score || a.chunk.file.localeCompare(b.chunk.file) || a.chunk.startLine - b.chunk.startLine);
  return { terms, hits: scored, indexSize: N };
}
