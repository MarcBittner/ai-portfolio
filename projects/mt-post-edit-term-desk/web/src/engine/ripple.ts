import { approvedFor, openFindings, readSource, sameForm, type Batch } from "./check";
import { fold, words } from "./text";
import type { Entry, Form } from "./types";

export interface Question {
  id: string;
  kind: "term" | "no-word" | "reading";
  entryIds: string[];
  /** Lines whose wording can still change with the answer. */
  lineIds: number[];
}

/** Two different source terms with one approved word, or a term with none: nobody but the project team can settle these. */
export function openQuestions(b: Batch): Question[] {
  const lines = new Map<string, number[]>();
  b.lines.forEach((l, i) => {
    for (const o of readSource(b, i)) for (const e of o.entry ? [o.entry] : []) {
      const ids = lines.get(e.id) ?? lines.set(e.id, []).get(e.id)!;
      if (!ids.includes(l.id)) ids.push(l.id);
    }
  });
  const used = b.entries.filter((e) => lines.has(e.id));
  const out: Question[] = [];
  const byWord = new Map<string, Entry[]>();
  for (const e of used) {
    const word = approvedFor(b, e);
    if (word) byWord.set(fold(word.base), [...(byWord.get(fold(word.base)) ?? []), e]);
    else out.push({ id: `no-word:${e.id}`, kind: "no-word", entryIds: [e.id], lineIds: lines.get(e.id)! });
  }
  for (const same of byWord.values()) {
    if (new Set(same.map((e) => fold(e.term))).size < 2) continue;
    const all = [...same].sort((x, y) => y.options.length - x.options.length);
    out.push({ id: `term:${all.map((x) => x.id).sort().join("+")}`, kind: "term", entryIds: all.map((x) => x.id),
      lineIds: [...new Set(all.flatMap((x) => lines.get(x.id)!))].sort((x, y) => x - y) });
  }
  return out;
}

export interface Report {
  term: string;
  oldWord: string;
  newWord: string;
  /** Confirmed lines that came back. */
  reopened: number[];
  reopenedWords: number;
  /** Unconfirmed lines that now need the new word too. */
  alsoOpen: number[];
  /** What a plain text search for the old word finds, and which of those must not be touched. */
  searchHits: number[];
  falseHits: number[];
  /** Search hits that do hold the term and pass the check already. */
  rightHits: number[];
}

const needsWork = (b: Batch, i: number, entryId: string) => openFindings(b, i).some((f) => f.entryId === entryId);

/** Puts the team's answer in force and brings back only the confirmed lines that no longer pass. */
export function answerTerm(b: Batch, entryId: string, word: Form): { batch: Batch; report: Report } {
  const entry = b.entries.find((e) => e.id === entryId) as Entry;
  const old = approvedFor(b, entry);
  const next: Batch = { ...b, decisions: { ...b.decisions, [entryId]: word } };
  const affected = b.lines.filter((_, i) => needsWork(next, i, entryId)).map((l) => l.id);
  const reopened = b.lines.filter((l) => l.confirmed && affected.includes(l.id));
  const searchHits = old && !sameForm(old, word)
    ? b.lines.filter((l) => fold(l.target).includes(fold(old.base))).map((l) => l.id) : [];
  const holdsTerm = (id: number) => readSource(next, b.lines.findIndex((l) => l.id === id)).some((o) => o.entry === entry);
  const untouched = searchHits.filter((id) => !affected.includes(id));
  const why = `“${entry.term}” is now “${word.base}”`;
  next.lines = b.lines.map((l) => (reopened.includes(l) ? { ...l, confirmed: false, reopened: why } : l));
  return { batch: next, report: {
    term: entry.term, oldWord: old?.base ?? "", newWord: word.base,
    reopened: reopened.map((l) => l.id), reopenedWords: reopened.reduce((s, l) => s + words(l.source), 0),
    alsoOpen: affected.filter((id) => !reopened.some((l) => l.id === id)),
    searchHits, falseHits: untouched.filter((id) => !holdsTerm(id)), rightHits: untouched.filter(holdsTerm),
  } };
}

/** Puts the team's reading of an unclear source line in force. */
export function answerReading(b: Batch, lineId: number, term: string, entryId: string): { batch: Batch; report: Report } {
  const i = b.lines.findIndex((l) => l.id === lineId);
  const entry = b.entries.find((e) => e.id === entryId) as Entry;
  const next: Batch = { ...b, lines: b.lines.map((l, k) => (k === i ? { ...l, readings: { ...l.readings, [term]: entryId } } : l)) };
  const back = b.lines[i].confirmed && openFindings(next, i).length > 0;
  if (back) next.lines[i] = { ...next.lines[i], confirmed: false, reopened: `“${term}” here means ${entry.reading}` };
  return { batch: next, report: {
    term, oldWord: "", newWord: entry.reading, reopened: back ? [lineId] : [], reopenedWords: back ? words(b.lines[i].source) : 0,
    alsoOpen: [], searchHits: [], falseHits: [], rightHits: [],
  } };
}
