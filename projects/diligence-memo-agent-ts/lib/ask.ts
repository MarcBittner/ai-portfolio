import { extractTerm } from "./extract";
import { redact } from "./redact";
import { tokens, type Index } from "./retrieval";
import { TERMS, type Term } from "./terms";

const THRESHOLD = 0.8;

export interface Answer {
  verdict: "answered" | "abstain";
  question: string;
  via: "rules";
  answer?: string;
  term?: string;
  doc?: string;
  doc_title?: string;
  page?: number;
  start?: number;
  end?: number;
  quote?: string;
  supersedes?: { doc: string; doc_title: string; page: number; value: string }[];
  scan?: boolean;
  coverage?: number;
  reason?: string;
  status?: string;
  queued?: string;
  model: { used: false; why: string };
}

export function route(question: string): Term | null {
  const q = question.toLowerCase();
  let best: { len: number; term: Term } | null = null;
  for (const t of TERMS) for (const a of t.aliases) if (q.includes(a) && (!best || a.length > best.len)) best = { len: a.length, term: t };
  return best ? best.term : null;
}

type Free =
  | { verdict: "answered"; answer: string; coverage: number; doc: string; page: number; start: number; end: number; quote: string }
  | { verdict: "abstain"; coverage?: number; reason: string };

function freeText(index: Index, question: string): Free {
  const qt = new Set(tokens(question));
  if (!qt.size) return { verdict: "abstain", reason: "question has no searchable terms" };
  const top = index.idf.size ? Math.max(...index.idf.values()) : 1;
  const weight = new Map<string, number>([...qt].map((t) => [t, index.idf.get(t) ?? top]));
  const total = [...weight.values()].reduce((a, b) => a + b, 0);
  let best = 0;
  let bestSpan: { doc: string; page: number; start: number; end: number; quote: string } | null = null;
  for (const h of index.search(question, null, 5)) {
    const ch = h.chunk;
    for (const m of ch.text.matchAll(/[^.;:\n]+(?:\.\d+[^.;:\n]*)*/g)) {
      const s = m[0].trim();
      if (s.length < 12) continue;
      const have = new Set(tokens(s));
      let cov = 0;
      for (const [t, w] of weight) if (have.has(t)) cov += w;
      cov /= total;
      if (cov > best) {
        const a = ch.start + m.index! + (m[0].length - m[0].trimStart().length);
        best = cov;
        bestSpan = { doc: ch.doc, page: ch.page, start: a, end: a + s.length, quote: s };
      }
    }
  }
  if (bestSpan && best >= THRESHOLD) {
    return { verdict: "answered", answer: bestSpan.quote, coverage: Math.round(best * 100) / 100, ...bestSpan };
  }
  const have = new Set(tokens(bestSpan ? bestSpan.quote : ""));
  const missing = [...qt].filter((t) => !have.has(t)).sort();
  return {
    verdict: "abstain",
    coverage: Math.round(best * 100) / 100,
    reason: `no passage covers the question (best coverage ${Math.round(best * 100)}%; missing: ${missing.join(", ")})`,
  };
}

export function answer(index: Index, rawQuestion: string): Answer {
  const question = redact(rawQuestion).text;
  const term = route(question);
  const model = { used: false as const, why: "no language model in this build; every answer is a tested rule over a retrieved passage" };
  if (term) {
    const c = extractTerm(index, term);
    if (c.status === "found") {
      return {
        verdict: "answered", answer: c.value!, term: term.key, via: "rules", question, model,
        doc: c.doc, doc_title: c.doc_title, page: c.page, start: c.start, end: c.end, quote: c.quote,
        supersedes: c.supersedes, scan: c.scan,
      };
    }
    return { verdict: "abstain", term: term.key, reason: c.reason!, status: c.status, via: "rules", question, model };
  }
  return { ...freeText(index, question), via: "rules", question, model } as Answer;
}
