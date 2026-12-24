import type { Doc } from "./types";

const TERM = String.raw`["“]([A-Z][^"”“\n]{0,60}?)["”]`;
const MEANS = new RegExp(String.raw`${TERM}\s+(?:means|shall mean|has the meaning|have the meaning|includes)\b`, "g");
const INLINE = new RegExp(String.raw`\((?:[^()"“”]{0,40}\s)?${TERM}\)`, "g");

/** Defined term -> ids of the clauses that define it. */
export function definitions(doc: Doc): Map<string, string[]> {
  const out = new Map<string, string[]>();
  for (const c of doc)
    for (const re of [MEANS, INLINE])
      for (const m of c.text.matchAll(re)) out.set(m[1], [...(out.get(m[1]) ?? []), c.id]);
  return out;
}

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
function forms(term: string): string[] {
  const f = [term, `${term}s`, `${term}es`];
  if (/[^aeiou]y$/.test(term)) f.push(`${term.slice(0, -1)}ies`);
  if (/ies$/.test(term)) f.push(`${term.slice(0, -3)}y`);
  if (/es$/.test(term)) f.push(term.slice(0, -2));
  if (/s$/.test(term)) f.push(term.slice(0, -1));
  return f;
}

/** Matches any of the terms, longest first, so that "Customer Data" is not read as "Customer". */
function matcher(terms: string[]): { re: RegExp; owner: Map<string, string> } | null {
  const owner = new Map<string, string>();
  for (const t of terms) for (const f of forms(t)) if (!owner.has(f) || f === t) owner.set(f, t);
  if (!owner.size) return null;
  const alt = [...owner.keys()].sort((a, b) => b.length - a.length).map(esc).join("|");
  return { re: new RegExp(`(?<![\\w"“])(?:${alt})(?![\\w"”])`, "g"), owner };
}

/** Where `lost` terms are still used, outside any definition of their own. */
export function usesOf(doc: Doc, lost: string[], all: string[]): Map<string, string[]> {
  const m = matcher([...new Set([...all, ...lost])]);
  const out = new Map<string, string[]>();
  if (!m) return out;
  for (const c of doc)
    for (const hit of c.text.matchAll(m.re)) {
      const t = m.owner.get(hit[0])!;
      if (lost.includes(t) && !out.get(t)?.includes(c.id)) out.set(t, [...(out.get(t) ?? []), c.id]);
    }
  return out;
}

/** The words in `text` that use one of the `lost` terms, as they are written there. */
export function mentions(text: string, lost: string[], all: string[]): string[] {
  const m = matcher([...new Set([...all, ...lost])]);
  return m ? [...new Set([...text.matchAll(m.re)].map((x) => x[0]).filter((w) => lost.includes(m.owner.get(w)!)))] : [];
}

const LEAD = /^(?:The|A|An|This|That|These|Those|If|Each|Any|All|Either|Neither|Both|No|Not|In|On|At|By|For|From|Subject|Where|When|Unless|Except|Upon|After|Before|Without|Nothing|Such|Other|Late|Clause|Clauses|It|Its|Their|To|Under|With)$/;
const ORDINARY = /^(?:Agreement|Contract|Party|Parties|Schedule|Appendix|Annex|Act|Clauses?|Sections?|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|January|February|March|April|May|June|July|August|September|October|November|December|England|Wales|Scotland|Ireland|English|I)$/;
const RUN = /[A-Z][a-z][\w’'-]*(?:[ ](?:(?:of|and)[ ])?[A-Z][a-z][\w’'-]*)*/g;

/** Capitalised phrases that read like defined terms but are not. Offsets are into `text`. */
export function undefinedPhrases(text: string, terms: string[]): { phrase: string; at: number }[] {
  const known = matcher(terms);
  const out: { phrase: string; at: number }[] = [];
  for (const m of text.matchAll(RUN)) {
    let phrase = m[0];
    let at = m.index;
    const starts = at === 0 || /(?:[.:;!?]\s+|\n\s*|\([a-z]\)\s*|["“])$/.test(text.slice(Math.max(0, at - 8), at));
    const words = phrase.split(" ");
    if (starts && (words.length !== 2 || LEAD.test(words[0]))) {
      const cut = words[0].length + 1;
      phrase = phrase.slice(cut);
      at += cut;
    }
    if (!phrase) continue;
    const rest = (known ? phrase.replace(known.re, " ") : phrase).split(/\s+/).filter((w) => w && !/^(?:of|and)$/.test(w) && !ORDINARY.test(w));
    if (rest.length) out.push({ phrase, at });
  }
  return out;
}

const LIKE = [["fee", "charge", "price", "payment", "sum"], ["loss", "damage", "cost", "liability"], ["data", "content", "document", "information"], ["service", "work", "deliverable"]];
const stem = (w: string) => w.toLowerCase().replace(/(?<=ss|x|ch|sh)es$|(?<!s)s$/, "");

/** The defined term most likely meant by `phrase`, or "". */
export function nearestTerm(phrase: string, terms: string[]): string {
  const words = phrase.split(" ").map(stem);
  const head = words[words.length - 1];
  let best = "";
  let score = 0;
  for (const t of terms) {
    const tw = t.split(" ").map(stem);
    const th = tw[tw.length - 1];
    const s = (th === head ? 3 : LIKE.some((g) => g.includes(th) && g.includes(head)) ? 2 : 0) + tw.filter((w) => words.includes(w)).length;
    if (s > score) [best, score] = [t, s];
  }
  return best;
}
