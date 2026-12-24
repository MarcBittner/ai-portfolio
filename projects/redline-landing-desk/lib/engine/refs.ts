import { numbers } from "./numbering";
import type { Doc } from "./types";

const NUM = String.raw`(?:\d+(?:\.\d+)*(?!\d|\.\d)|⟦[\w-]+⟧)(?:\([a-z]{1,4}\))*`;
const UNIT = String.raw`(?!\s*(?:%|per\s?cent|(?:business|working|calendar)\s|days?\b|weeks?\b|months?\b|years?\b|hours?\b))`;
const LIST = new RegExp(
  String.raw`\b(?:clauses?|sections?|paragraphs?|articles?)\s+${NUM}(?:\s*(?:,\s*(?:and|or)?|and|or|to|–|-)\s*${NUM}${UNIT})*`, "gi");
/** "clause 4 of the Head Agreement", "section 90 of the Companies Act" belong to another document. */
const ELSEWHERE = /^\s+(?:of|to)\s+(?:(?:the|that|an?)\s+)?(?!(?:the\s+)?Agreement\b)[A-Z]|^\s+(?:the\s+)?(?:[A-Z][a-z]+\s+){1,5}Act\b/;
const ONE = /⟦([\w-]+)⟧|\d+(?:\.\d+)*/g;
const TOKEN = /⟦([\w-]+)⟧/g;

/** Removes our own marker characters and whatever PostgreSQL cannot store (control characters, half emoji). */
export const clean = (s: string) =>
  s.replace(/[⟦⟧]/g, "").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, "").replace(/\p{Surrogate}/gu, "");

function eachList(text: string, fn: (list: string) => string): string {
  return text.replace(LIST, (list: string, offset: number) =>
    ELSEWHERE.test(text.slice(offset + list.length, offset + list.length + 120)) ? list : fn(list));
}

/** Swaps the numbers of internal references for the clauses they mean. Unknown numbers stay as typed. */
export function bind(text: string, ids: Map<string, string>): string {
  return eachList(text, (list) => list.replace(ONE, (n, bound) => (bound ? n : ids.has(n) ? `⟦${ids.get(n)}⟧` : n)));
}

export function render(text: string, nums: Map<string, string>, old?: Map<string, string>): string {
  return text.replace(TOKEN, (_, id) => nums.get(id) || `${old?.get(id) ?? "?"} [deleted]`);
}

/** Numbers in internal references that match no clause. */
export function looseRefs(text: string): string[] {
  const out: string[] = [];
  eachList(text, (list) => {
    for (const m of list.matchAll(ONE)) if (!m[1]) out.push(m[0]);
    return list;
  });
  return out;
}

export const refIds = (text: string): string[] => [...text.matchAll(TOKEN)].map((m) => m[1]);

/** Each reference phrase ("Clauses 3, 4.2 and 4.3") of a bound text. */
export function refPhrases(text: string): string[] {
  const out: string[] = [];
  eachList(text, (list) => {
    if (refIds(list).length) out.push(list);
    return list;
  });
  return out;
}

/** How a clause is named to a reader: its heading, or how it begins. */
export function label(doc: Doc, id: string): string {
  const c = doc.find((x) => x.id === id);
  if (!c) return "";
  if (c.heading) return c.heading;
  const t = render(c.text, numbers(doc)).replace(/\s+/g, " ");
  return t.length > 110 ? `${t.slice(0, 107).replace(/\s\S*$/, "")}…` : t.replace(/[.;,]$/, "");
}
