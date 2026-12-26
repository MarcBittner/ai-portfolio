import { betterOption, passageState } from "./check";
import { type Block, base, type Doc, LETTERS, parse, PICTURE, plain, type Question, TO_CHECK, writeQuestion } from "./parse";
import { longestPicks } from "./shortcuts";
import { contentWords, normal, sentences, shared, support, wordCount } from "./words";

/** Every fix takes the draft as text and gives the draft back as text, so undo and the editor see one thing. */
function replaceLines(text: string, from: number, to: number, put: string[]): string {
  const lines = text.split("\n");
  lines.splice(from, to - from + 1, ...put);
  return lines.join("\n");
}

export function replaceQuestion(text: string, q: Question): string {
  const old = parse(text).questions.find((x) => x.n === q.n);
  return old ? replaceLines(parse(text).text, old.line, old.end, writeQuestion(q).split("\n")) : text;
}

function edit(text: string, n: number, change: (q: Question, doc: Doc) => Question | null): string {
  const doc = parse(text);
  const q = doc.questions.find((x) => x.n === n);
  const next = q && change(q, doc);
  return next ? replaceQuestion(doc.text, next) : doc.text;
}

export const setKey = (text: string, n: number, answer: number) => edit(text, n, (q) => ({ ...q, answer, keyChecked: false }));
export const confirmKey = (text: string, n: number) => edit(text, n, (q) => ({ ...q, keyChecked: true }));
export const setObjective = (text: string, n: number, objective: number) => edit(text, n, (q) => ({ ...q, objective: String(objective) }));

export function removeQuestion(text: string, n: number): string {
  const doc = parse(text);
  const q = doc.questions.find((x) => x.n === n);
  if (!q) return doc.text;
  const lines = doc.text.split("\n");
  const blank = lines[q.end + 1]?.trim() === "" ? 1 : 0;
  return replaceLines(doc.text, q.line, q.end + blank, []);
}

const JOIN = /(,? (?:because|since) |, (?:so that|so|which|as) )/i;

/** The key without its explanation, or null when there is no safe place to cut. */
export function cutKey(q: Question): { key: string; why: string } | null {
  if (q.answer < 0) return null;
  const picks = longestPicks(q);
  if (picks.length !== 1 || picks[0] !== q.answer || betterOption(q) >= 0) return null;
  const said = q.options[q.answer];
  const m = JOIN.exec(said);
  if (!m || wordCount(said.slice(0, m.index)) < 3) return null;
  const rest = said.slice(m.index + m[0].length).replace(/[.\s]*$/, "");
  const word = m[1].replace(/,/g, "").trim().toLowerCase();
  const start = word === "which" ? "This" : word === "since" || word === "as" ? "Because" : word[0].toUpperCase() + word.slice(1);
  return { key: said.slice(0, m.index), why: `${start} ${rest}.` };
}

export const cuttable = (text: string) => parse(text).questions.filter((q) => cutKey(q)).map((q) => q.n);

export function trimKeys(text: string): string {
  let out = parse(text).text;
  for (const n of cuttable(out))
    out = edit(out, n, (q) => {
      const cut = cutKey(q)!;
      return { ...q, options: q.options.map((o, i) => (i === q.answer ? cut.key : o)), why: [q.why, cut.why].filter(Boolean).join(" ") };
    });
  return out;
}

const FIXED_ORDER = /\b(above|these)\b|\b[A-H] (and|or) [A-H]\b/;

/** Moves keys so that each letter is used about equally often. The choice among equal letters comes from the words of the question. */
export function spreadKeys(text: string): string {
  let out = parse(text).text;
  const used = Array(LETTERS.length).fill(0);
  for (const { n } of parse(out).questions)
    out = edit(out, n, (q) => {
      if (q.answer < 0) return null;
      if (q.options.some((o) => FIXED_ORDER.test(o))) { used[q.answer]++; return null; }
      const low = Math.min(...used.slice(0, q.options.length));
      const free = q.options.map((_, i) => i).filter((i) => used[i] === low);
      const to = free[[...q.stem].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7) % free.length];
      used[to]++;
      const options = [...q.options];
      [options[q.answer], options[to]] = [options[to], options[q.answer]];
      return { ...q, options, answer: to };
    });
  return out;
}

/** The sentence of the lesson that fits a question and its key best. With no such sentence, one that backs another answer, so the key comes into doubt. */
export function closestPassage(doc: Doc, q: Question): string | null {
  if (q.answer < 0) return null;
  const own = closestTo(doc, q, q.options[q.answer], 0.3);
  if (own) return own;
  for (const o of q.options) {
    const s = closestTo(doc, q, o, 0.5);
    if (s && betterOption({ ...q, passage: s }) >= 0) return s;
  }
  return null;
}

function closestTo(doc: Doc, q: Question, key: string, least: number): string | null {
  let best = "", top = 0;
  for (const b of doc.lesson) {
    if (b.kind === "heading") continue;
    for (const s of sentences(plain(b.raw))) {
      if (support(key, s) < least || shared(`${q.stem} ${key}`, s) < 2) continue;
      const score = support(key, s) * 2 + support(q.stem, s);
      if (score > top) { top = score; best = s; }
    }
  }
  return best || null;
}

export const linkable = (text: string) => {
  const doc = parse(text);
  return doc.questions.filter((q) => passageState(doc, q) !== "taught" && closestPassage(doc, q)).map((q) => q.n);
};

export function linkPassages(text: string, only?: number): string {
  let out = parse(text).text;
  for (const n of linkable(out)) if (only === undefined || only === n) out = edit(out, n, (q, doc) => ({ ...q, passage: closestPassage(doc, q)! }));
  return out;
}

/** A starting point made from the question and its key. It says no more than they do. */
export function draftPassage(q: Question): string {
  const asked = sentences(q.stem).at(-1) ?? q.stem;
  const key = (q.options[q.answer] ?? "").replace(/[.\s]*$/, "");
  return [asked, `${key}.`, q.why].filter(Boolean).join(" ");
}

export function addPassage(text: string, n: number, written?: string): string {
  const doc = parse(text);
  const q = doc.questions.find((x) => x.n === n);
  if (!q || q.answer < 0) return doc.text;
  const body = (written ?? draftPassage(q)).replace(/\s+/g, " ").trim();
  const key = q.options[q.answer];
  const list = sentences(body);
  const passage = written ? list.reduce((a, s) => (support(key, s) > support(key, a) ? s : a), list[0]) : key.replace(/[.\s]*$/, "");
  const withPassage = replaceQuestion(doc.text, { ...q, passage: plain(passage) });
  const at = doc.lesson.at(-1);
  const lines = withPassage.split("\n");
  // The lesson normally stands above the questions, so its line numbers still hold.
  const line = at && at.line < q.line ? at.end + 1 : (parse(withPassage).lesson.at(-1)?.end ?? parse(withPassage).questions[0].line - 2) + 1;
  lines.splice(line, 0, "", `${body} ${TO_CHECK}`);
  return lines.join("\n");
}

function editBlock(text: string, match: (b: Block) => boolean, change: (raw: string) => string): string {
  const doc = parse(text);
  const b = doc.lesson.find((x) => x.kind !== "heading" && match(x));
  if (!b) return doc.text;
  const raw = change(b.raw).replace(/ {2,}/g, " ").trim();
  const first = doc.text.split("\n")[b.line];
  const lead = b.kind === "item" ? /^\s*(?:[-*•]|\d+[.)])\s+/.exec(first)?.[0] ?? "" : b.kind === "quote" ? "> " : "";
  return replaceLines(doc.text, b.line, b.end, raw ? [lead + raw] : []);
}

export const removeSentence = (text: string, quote: string) =>
  editBlock(text, (b) => sentences(b.raw).includes(quote), (raw) => raw.replace(quote, () => ""));

export const markRead = (text: string, quote: string) => editBlock(text, (b) => b.raw === quote, (raw) => raw.replaceAll(TO_CHECK, ""));

/** Null when the words do not name something a colleague could look up. */
export function addSource(text: string, quote: string, source: string): string | null {
  const said = source.trim().replace(/\s+/g, " ").replace(/[([]/g, "%28").replace(/[)\]]/g, "%29");
  const link = /^https?:\/\/[^\s/]+\.[^\s/]+/i.test(said);
  const work = said.length >= 12 && /\b(1[5-9]|20)\d\d\b/.test(said) && wordCount(said) >= 3;
  if (said.length > 300 || !(link || work)) return null;
  const end = /[.!?]["'”’]*$/.exec(quote)?.index ?? quote.length;
  const next = `${quote.slice(0, end)} (Source: ${link ? said : said.replace(/%28|%29/g, "")})${quote.slice(end) || "."}`;
  return editBlock(text, (b) => sentences(b.raw).includes(quote), (raw) => raw.replace(quote, () => next));
}

export function removePicture(text: string, file: string): string {
  const doc = parse(text);
  const credits = new Set(doc.credits.filter((c) => normal(c.file) === normal(file)).map((c) => c.line));
  const at = new Set(doc.pictures.filter((p) => p.file === file).map((p) => p.line));
  const out: string[] = [];
  doc.text.split("\n").forEach((l, i) => {
    if (credits.has(i)) return;
    if (!at.has(i)) { out.push(l); return; }
    const left = l.replace(PICTURE, (m, _alt, path) => (base(path) === file ? "" : m)).trim();
    if (left) out.push(left);
    else if (out.at(-1) === "") out.pop();
  });
  return out.join("\n");
}

export const suggestObjective = (doc: Doc, q: Question): number | null => {
  const said = `${q.stem} ${q.options[q.answer] ?? ""}`;
  const hits = doc.objectives.map((o) => ({ n: o.n, hit: shared(o.text, said) / Math.max(1, contentWords(o.text).size) })).sort((a, b) => b.hit - a.hit);
  return hits[0]?.hit && hits[0].hit > (hits[1]?.hit ?? 0) ? hits[0].n : null;
};
