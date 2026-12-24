import { GLOSSARY, MACHINE, SOURCE } from "./data/sample";
import { approvedFor, newLines, openFindings, stamp, type Batch } from "./engine/check";
import { parseGlossary } from "./engine/glossary";
import { answerReading, answerTerm, openQuestions, type Question, type Report } from "./engine/ripple";
import { LANGUAGE, words } from "./engine/text";
import type { Finding, Form, Line, Locale } from "./engine/types";

export interface Asked extends Question {
  status: "new" | "sent" | "answered";
  text: string;
  /** Only for a question about one source line. */
  term?: string;
  answer?: string;
  report?: Report;
}

/** All a visitor's work on one locale. It lives in the visitor's browser and nowhere else. */
export interface Desk {
  locale: Locale;
  glossary: string;
  lines: Line[];
  decisions: Batch["decisions"];
  asked: Asked[];
  own: boolean;
  xliff: string;
}

export const LOCALES = Object.keys(LANGUAGE) as Locale[];

export const sampleDesk = (locale: Locale): Desk => ({
  locale, glossary: GLOSSARY[locale], decisions: {}, asked: [], own: false, xliff: "",
  lines: newLines(SOURCE.map((s, i) => [s, MACHINE[locale][i]])),
});

const parsed = new Map<string, Batch["entries"]>();
export function batchOf(d: Desk): Batch {
  let entries = parsed.get(d.glossary);
  if (!entries) parsed.set(d.glossary, (entries = parseGlossary(d.glossary).entries));
  return { locale: d.locale, entries, decisions: d.decisions, lines: d.lines };
}

/** Questions already handled, then those the glossary raises by itself. */
export function questions(d: Desk): Asked[] {
  const b = batchOf(d);
  const settled = new Set(d.asked.map((q) => q.id));
  return [...d.asked, ...openQuestions(b).filter((q) => !settled.has(q.id)).map((q): Asked => ({ ...q, status: "new", text: draft(d, q) }))];
}

export const waits = (d: Desk) => {
  const open = questions(d).filter((q) => q.status !== "answered");
  return (l: Line) => open.some((q) => q.lineIds.includes(l.id));
};

export function draft(d: Desk, q: Question, term?: string): string {
  const b = batchOf(d);
  const [a, z] = q.entryIds.map((id) => b.entries.find((e) => e.id === id)!);
  const line = d.lines.find((l) => l.id === q.lineIds[0])!;
  const language = LANGUAGE[d.locale];
  if (q.kind === "reading") {
    return `Line ${line.id}: “${line.source}”\nDoes “${term}” mean ${q.entryIds.map((id) => b.entries.find((e) => e.id === id)!).map((e) => e.reading || `“${e.approved?.base}”`).join(" or ")}? The ${language} word is different: “${approvedFor(b, a)?.base}” or “${approvedFor(b, z)?.base}”.`;
  }
  if (q.kind === "no-word") return `The glossary has no ${language} word for “${a.term}”. It is in line ${q.lineIds.join(", ")}, first in: “${line.source}”\nWhich word should we use?`;
  const both = d.lines.find((l) => q.lineIds.includes(l.id) && [a, z].every((e) => l.source.toLowerCase().includes(e.term.toLowerCase()))) ?? line;
  const word = approvedFor(b, a)!.base;
  const options = a.options.length ? ` Options for “${a.term}”: ${a.options.map((o) => `“${o.base}”`).join(", ")}.` : "";
  return `The glossary gives “${word}” for both “${a.term}” and “${z.term}”. In line ${both.id} the reader cannot tell them apart: “${both.source}”\nMay both stay “${word}”, or should one change?${options}\nUntil you answer we use “${word}” for both.`;
}

const setLine = (d: Desk, id: number, part: Partial<Line>): Desk => ({ ...d, lines: d.lines.map((l) => (l.id === id ? { ...l, ...part } : l)) });
const at = (d: Desk, id: number) => d.lines.findIndex((l) => l.id === id);
export const findingsOf = (d: Desk, id: number) => openFindings(batchOf(d), at(d, id));

export const write = (d: Desk, id: number, target: string) => (d.lines[at(d, id)].target === target ? d : setLine(d, id, { target, confirmed: false }));
export const confirm = (d: Desk, id: number) => (findingsOf(d, id).length ? d : setLine(d, id, { confirmed: true, reopened: "" }));
export const reopen = (d: Desk, id: number) => setLine(d, id, { confirmed: false });
export const choose = (d: Desk, id: number, term: string, entryId: string) =>
  setLine(d, id, { readings: { ...d.lines[at(d, id)].readings, [term]: entryId }, confirmed: false });
export function keep(d: Desk, id: number, f: Finding, reason: string): Desk {
  const line = d.lines[at(d, id)];
  return reason.trim() ? setLine(d, id, { kept: { ...line.kept, [stamp(line, f)]: reason.trim() } }) : d;
}
export function confirmClean(d: Desk): Desk {
  const b = batchOf(d);
  return { ...d, lines: d.lines.map((l, i) => (l.confirmed || openFindings(b, i).length ? l : { ...l, confirmed: true, reopened: "" })) };
}

export function send(d: Desk, q: Asked): Desk {
  const sent: Asked = { ...q, status: "sent" };
  return { ...d, asked: d.asked.some((x) => x.id === q.id) ? d.asked.map((x) => (x.id === q.id ? sent : x)) : [...d.asked, sent] };
}

/** Asks about one source line and goes on with a provisional meaning, so the day does not stop. */
export function askReading(d: Desk, id: number, term: string, entryIds: string[]): Desk {
  const q: Question = { id: `reading:${id}:${term}`, kind: "reading", entryIds, lineIds: [id] };
  return send(choose(d, id, term, entryIds[0]), { ...q, status: "new", term, text: draft(d, q, term) });
}

export function answer(d: Desk, q: Asked, entryId: string, word: Form): Desk {
  const b = batchOf(d);
  const { batch, report } = q.kind === "reading" ? answerReading(b, q.lineIds[0], q.term!, entryId) : answerTerm(b, entryId, word);
  const entry = b.entries.find((e) => e.id === entryId)!;
  const said = q.kind === "reading" ? `“${q.term}” means ${entry.reading}.`
    : q.kind === "term" && report.oldWord === report.newWord ? `Both terms stay “${report.oldWord}”.` : `“${entry.term}” is “${word.base}”.`;
  // The lines as they were when the answer came: later edits must not change what the report says.
  const done: Asked = { ...q, status: "answered", answer: said, report };
  return { ...d, lines: batch.lines, decisions: batch.decisions, asked: d.asked.some((x) => x.id === q.id) ? d.asked.map((x) => (x.id === q.id ? done : x)) : [...d.asked, done] };
}

/** The next line that needs a person: first those with findings, then those only waiting for a confirmation. */
export function nextLine(d: Desk, after: number): number | null {
  const order = [...d.lines.filter((l) => l.id > after), ...d.lines.filter((l) => l.id <= after)].filter((l) => !l.confirmed);
  return (order.find((l) => findingsOf(d, l.id).length) ?? order[0])?.id ?? null;
}

/** What to do next, and the place on the page where it is done. */
export function nextStep(d: Desk): { text: string; at: "bar" | "questions" | number } | null {
  const open = questions(d).find((q) => q.status !== "answered");
  const line = nextLine(d, 0);
  if (line === null && !open) return null;
  if (!d.lines.some((l) => l.confirmed) && line !== null && findingsOf(d, line).some((f) => f.fix)) return { text: `Start here: in line ${line}, press Suggest an edit.`, at: line };
  if (d.lines.some((l) => !l.confirmed && !l.reopened && !findingsOf(d, l.id).length)) return { text: "Next: press Confirm all clean lines.", at: "bar" };
  if (open) return { text: open.status === "new" ? "Next: press Send question." : "Next: play the project team and press Receive this answer.", at: "questions" };
  const back = d.lines.find((l) => l.reopened && !l.confirmed);
  return back ? { text: `Next: correct line ${back.id}, which came back.`, at: back.id } : { text: `Next: settle line ${line}.`, at: line! };
}

export function progress(d: Desk) {
  const wait = waits(d);
  const sum = (ls: Line[]) => ls.reduce((s, l) => s + words(l.source), 0);
  const confirmed = d.lines.filter((l) => l.confirmed);
  return {
    lines: d.lines.length, words: sum(d.lines), confirmed: confirmed.length, confirmedWords: sum(confirmed),
    provisional: confirmed.filter(wait).length,
    withFindings: d.lines.filter((l) => findingsOf(d, l.id).length).length,
    questions: questions(d).filter((q) => q.status !== "answered").length,
  };
}

/** Minutes of an eight-hour day that `n` words take at the visitor's daily pace. */
export const minutes = (n: number, perDay: number) => (perDay > 0 ? Math.round((n / perDay) * 480) : 0);

const KEY = "post-edit-term-desk/1";
export interface Saved { locale: Locale; pace: number; desks: Partial<Record<Locale, Desk>> }
const fresh = (): Saved => ({ locale: "de-DE", pace: 3800, desks: {} });
const sound = (d: Desk) => Array.isArray(d?.lines) && d.lines.every((l) => typeof l.source === "string" && typeof l.target === "string" && !!l.kept && !!l.readings)
  && Array.isArray(d.asked) && typeof d.glossary === "string" && !!d.decisions;

export function load(store: Pick<Storage, "getItem">): Saved {
  try {
    const s = JSON.parse(store.getItem(KEY) ?? "null") as Saved | null;
    if (s && LOCALES.includes(s.locale) && Object.values(s.desks).every((d) => sound(d!))) return { ...fresh(), ...s };
  } catch { /* unreadable or blocked storage: start with the sample */ }
  return fresh();
}
export function save(store: Pick<Storage, "setItem">, s: Saved): boolean {
  try {
    store.setItem(KEY, JSON.stringify(s));
    return true;
  } catch {
    return false;
  }
}
