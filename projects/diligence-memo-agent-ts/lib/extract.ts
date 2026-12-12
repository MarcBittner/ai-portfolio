import type { Chunk, Index } from "./retrieval";
import { TERMS, type Term } from "./terms";

const AMEND = "lease_amendment";

export interface Config {
  ocrRepair: boolean;
  unreadableCheck: boolean;
}
export const VARIANTS: Record<string, Config> = {
  full: { ocrRepair: true, unreadableCheck: true },
  no_ocr_repair: { ocrRepair: false, unreadableCheck: true },
  no_unreadable_check: { ocrRepair: true, unreadableCheck: false },
};
const FULL = VARIANTS.full;

export interface Candidate {
  doc: string;
  doc_title: string;
  date: string;
  page: number;
  start: number;
  end: number;
  quote: string;
  raw: string;
  display: string;
  scan: boolean;
}

export interface Claim {
  term: string;
  label: string;
  section: string;
  retrieved: { doc: string; page: number; score: number }[];
  status: "found" | "review" | "not_found" | "approved" | "corrected" | "confirmed_absent";
  value: string | null;
  hint?: { doc: string; page: number } | null;
  reason?: string;
  last_readable?: { doc: string; page: number; display: string };
  doc?: string;
  doc_title?: string;
  page?: number;
  start?: number;
  end?: number;
  quote?: string;
  scan?: boolean;
  note?: string;
  supersedes?: { doc: string; doc_title: string; page: number; value: string }[];
  queue_status?: string;
  reviewer_note?: string | null;
  reviewer_attested?: boolean;
}

export function verify(index: Index, c: { doc: string; page: number; start: number; end: number; quote: string; raw: string }): boolean {
  const doc = index.docs.get(c.doc);
  if (!doc || c.page < 1 || c.page > doc.pages.length) return false;
  const text = doc.pages[c.page - 1].text;
  return text.slice(c.start, c.end) === c.quote && c.quote.includes(c.raw);
}

function candidate(index: Index, term: Term, chunk: Chunk, m: RegExpExecArray): Candidate {
  const d = index.docs.get(chunk.doc)!;
  const raw = m.groups!.v;
  return {
    doc: d.id,
    doc_title: d.title,
    date: d.date,
    page: chunk.page,
    start: chunk.start + m.index,
    end: chunk.start + m.index + m[0].length,
    quote: m[0],
    raw,
    display: term.fmt(raw.split(/\s+/).join(" ")),
    scan: d.pages[chunk.page - 1].info.scan,
  };
}

export function extractTerm(index: Index, term: Term, cfg: Config = FULL): Claim {
  const hits = index.search(term.query, term.dtypes, 8);
  const cands: Candidate[] = [];
  const unreadable: { doc: string; doc_title: string; date: string; page: number }[] = [];
  const seen = new Set<string>();
  const ordered = [...hits].sort((a, b) => {
    const da = index.docs.get(a.chunk.doc)!.date;
    const db = index.docs.get(b.chunk.doc)!.date;
    return da < db ? -1 : da > db ? 1 : 0;
  });
  for (const h of ordered) {
    const ch = h.chunk;
    const m = term.pattern.exec(ch.text);
    const key = `${ch.doc}|${ch.page}|${ch.start}`;
    if (seen.has(key)) continue;
    seen.add(key);
    if (m) {
      const c = candidate(index, term, ch, m);
      if (verify(index, c)) cands.push(c);
    } else if (term.topic && ch.dtype === AMEND && term.topic.test(ch.text)) {
      const d = index.docs.get(ch.doc)!;
      unreadable.push({ doc: d.id, doc_title: d.title, date: d.date, page: ch.page });
    }
  }
  const base = {
    term: term.key,
    label: term.label,
    section: term.section,
    retrieved: hits.slice(0, 4).map((h) => ({ doc: h.chunk.doc, page: h.chunk.page, score: h.score })),
  };
  if (!cands.length) {
    if (unreadable.length && cfg.unreadableCheck) {
      const u = unreadable[unreadable.length - 1];
      return { ...base, status: "review", value: null, hint: { doc: u.doc, page: u.page },
        reason: `${u.doc_title} p.${u.page} changes this term but the value cannot be read` };
    }
    const top = base.retrieved[0];
    return { ...base, status: "not_found", value: null, hint: top ? { doc: top.doc, page: top.page } : null,
      reason: hits.length ? "retrieved passages contain no value for this term" : "no passage retrieved" };
  }
  const win = term.chain ? cands[cands.length - 1] : cands[0];
  const earlier = term.chain ? cands.filter((c) => c !== win) : [];
  if (term.chain && cfg.unreadableCheck) {
    const later = unreadable.filter((u) => u.date > win.date);
    if (later.length) {
      const u = later[later.length - 1];
      return { ...base, status: "review", value: null, hint: { doc: u.doc, page: u.page },
        reason: `${u.doc_title} p.${u.page} changes this term but the value cannot be read; last readable value is ${win.display} (${win.doc_title} p.${win.page})`,
        last_readable: { doc: win.doc, page: win.page, display: win.display } };
    }
  }
  const out: Claim = {
    ...base,
    status: "found",
    value: win.display,
    doc: win.doc,
    hint: { doc: win.doc, page: win.page },
    doc_title: win.doc_title,
    page: win.page,
    start: win.start,
    end: win.end,
    quote: win.quote,
    scan: win.scan,
    supersedes: earlier.map((c) => ({ doc: c.doc, doc_title: c.doc_title, page: c.page, value: c.display })),
  };
  if (win.scan) out.note = "read from a scanned page; confirm against the image";
  return out;
}

export function extractAll(index: Index, cfg: Config = FULL): Claim[] {
  return TERMS.map((t) => extractTerm(index, t, cfg));
}
