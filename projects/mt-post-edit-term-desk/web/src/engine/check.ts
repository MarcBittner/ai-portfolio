import { swapWord } from "./grammar";
import { findForms, findTerms, type Hit } from "./match";
import { numberFaults, formatNumber } from "./numbers";
import { styleFaults } from "./style";
import { clean, fold, names, withoutNames } from "./text";
import type { Decisions, Edit, Entry, Finding, Form, Line, Locale, Occurrence } from "./types";

export interface Batch { locale: Locale; entries: Entry[]; decisions: Decisions; lines: Line[] }

export const newLines = (pairs: [string, string][]): Line[] =>
  pairs.map(([source, target], i) => ({ id: i + 1, source: clean(source), target: clean(target), machine: clean(target), confirmed: false, reopened: "", readings: {}, kept: {} }));

/** The word in force: the team's answer, else the glossary. */
export const approvedFor = (b: Pick<Batch, "decisions">, e: Entry): Form | null => b.decisions[e.id] ?? e.approved;
export const sameForm = (a: Form | null, b: Form | null) => !!a && !!b && fold(a.base) === fold(b.base);
const label = (e: Entry) => (e.reading ? `“${e.term}” (${e.reading})` : `“${e.term}”`);

const clueHits = (text: string, clues: string[]) => findTerms(text, clues).map((h) => h.term);

/** Remembers a result per line object. Lines are never changed in place, and their neighbours' sources stay the same. */
function perLine<T>(work: (b: Batch, i: number) => T) {
  const known = new WeakMap<Line, { entries: Entry[]; decisions: Decisions; value: T }>();
  return (b: Batch, i: number): T => {
    const hit = known.get(b.lines[i]);
    if (hit && hit.entries === b.entries && hit.decisions === b.decisions) return hit.value;
    const value = work(b, i);
    known.set(b.lines[i], { entries: b.entries, decisions: b.decisions, value });
    return value;
  };
}

const grouped = new WeakMap<Entry[], Map<string, Entry[]>>();
function meanings(entries: Entry[]): Map<string, Entry[]> {
  let byTerm = grouped.get(entries);
  if (!byTerm) {
    grouped.set(entries, (byTerm = new Map()));
    for (const e of entries) byTerm.set(fold(e.term), [...(byTerm.get(fold(e.term)) ?? []), e]);
  }
  return byTerm;
}

/** Every glossary term in a source line, with the meaning its context points to, or none when the context is not clear. */
export const readSource = perLine((b, i): Occurrence[] => {
  const line = b.lines[i];
  const byTerm = meanings(b.entries);
  return findTerms(withoutNames(line.source), [...byTerm.values()].map((es) => es[0].term)).map((h) => {
    const candidates = byTerm.get(fold(h.term))!;
    const made = (entry: Entry | null, why: string): Occurrence => ({ ...h, entry, candidates, why });
    const picked = candidates.find((e) => e.id === line.readings[fold(h.term)]);
    if (picked) return made(picked, "you chose this meaning");
    if (candidates.length === 1 || candidates.every((e) => sameForm(approvedFor(b, e), approvedFor(b, candidates[0])))) return made(candidates[0], "");
    // A clue in the line counts twice, a neighbouring line once. A lead of one is not enough to decide.
    const scored = candidates.map((entry) => {
      const here = [...new Set(clueHits(line.source, entry.clues))];
      const near = [i - 1, i + 1].filter((k) => b.lines[k] && clueHits(b.lines[k].source, entry.clues).length).length;
      return { entry, here, score: here.length * 2 + near };
    }).sort((x, y) => y.score - x.score);
    if (scored[0].score - scored[1].score < 2) return made(null, "");
    return made(scored[0].entry, scored[0].here.length ? `read from: ${scored[0].here.join(", ")}` : "read from the lines around it");
  });
});

interface Need { entry: Entry; count: number; good: Form; bad: Form[] }

function needs(b: Batch, occurrences: Occurrence[]): Need[] {
  const out = new Map<string, Need>();
  for (const { entry, candidates } of occurrences) {
    const good = entry && approvedFor(b, entry);
    if (!entry || !good) continue;
    const seen = out.get(entry.id);
    if (seen) { seen.count++; continue; }
    const others = candidates.filter((c) => c !== entry).flatMap((c) => approvedFor(b, c) ?? []);
    const bad = [...entry.avoid, ...entry.options, ...others, ...(entry.approved ? [entry.approved] : [])].filter((x) => !sameForm(x, good));
    out.set(entry.id, { entry, count: 1, good, bad });
  }
  return [...out.values()];
}

/** Which of several equal words stands for this term? Known only when source and target have the same number of them. */
function pickHits(b: Batch, occurrences: Occurrence[], need: Need, wrong: Hit[]): Hit[] | null {
  const key = wrong[0].key;
  const same = wrong.filter((h) => h.key === key);
  const inOrder = occurrences.filter((o) => o.entry && (o.entry === need.entry || fold(approvedFor(b, o.entry)?.base ?? "") === key));
  if (inOrder.every((o) => o.entry === need.entry)) return same;
  if (inOrder.length !== same.length) return null;
  return same.filter((_, k) => inOrder[k].entry === need.entry);
}

function termFindings(b: Batch, line: Line, occurrences: Occurrence[]): Finding[] {
  const wanted = needs(b, occurrences);
  if (!wanted.length) return [];
  const others = b.entries.flatMap((e) => approvedFor(b, e) ?? []);
  const hits = findForms(withoutNames(line.target), [...wanted.flatMap((n) => [n.good, ...n.bad]), ...others], b.locale);
  const out: Finding[] = [];
  for (const need of wanted) {
    const goodKey = fold(need.good.base);
    const badKeys = new Set(need.bad.map((x) => fold(x.base)));
    const found = hits.filter((h) => h.key === goodKey).length;
    const sharers = (key: string) => wanted.filter((n) => n !== need && fold(n.good.base) === key).reduce((s, n) => s + n.count, 0);
    let wrong = hits.filter((h) => badKeys.has(h.key));
    if (found) wrong = wrong.filter((h) => hits.filter((x) => x.key === h.key).length > sharers(h.key));
    if (found && !wrong.length) continue;
    const base = { key: `term:${need.entry.id}`, kind: "term" as const, blocking: true, entryId: need.entry.id, term: need.entry.term };
    if (!wrong.length) {
      const inside = hits.find((h) => h.key.includes(goodKey));
      const owner = inside && b.entries.find((e) => fold(approvedFor(b, e)?.base ?? "") === inside.key);
      out.push({ ...base, fix: null, message: owner
        ? `“${inside.form.base}” is the word for ${label(owner)}. For ${label(need.entry)} use “${need.good.base}”.`
        : `${label(need.entry)} is in the source, but “${need.good.base}” is not in the target.` });
      continue;
    }
    const shown = line.target.slice(wrong[0].start, wrong[0].end);
    const clash = b.entries.find((e) => e !== need.entry && fold(e.term) === fold(need.entry.term) && fold(approvedFor(b, e)?.base ?? "") === wrong[0].key);
    const was = b.decisions[need.entry.id] && fold(need.entry.approved?.base ?? "") === wrong[0].key;
    const message = was ? `The project team decided: ${label(need.entry)} is now “${need.good.base}”, not “${wrong[0].form.base}”.`
      : clash ? `Wrong meaning. “${shown}” is ${clash.reading}. This source line means ${need.entry.reading}: use “${need.good.base}”.`
        : `“${shown}” is not the approved word for ${label(need.entry)}. Use “${need.good.base}”.`;
    out.push({ ...base, message, fix: () => {
      const picked = pickHits(b, occurrences, need, wrong);
      if (!picked?.length) return null;
      let text = line.target;
      const changes: string[] = [];
      for (const h of [...picked].reverse()) {
        const r = swapWord(text, h, h.form, need.good, b.locale);
        text = r.text;
        changes.unshift(r.change + (r.note ? `. ${r.note}` : ""));
      }
      return { text, change: changes.join("; ") };
    } });
  }
  return out;
}

function nameFindings(line: Line): Finding[] {
  const left = names(line.target);
  const lost = names(line.source).filter((s) => {
    const k = left.findIndex((t) => t.text === s.text);
    if (k >= 0) left.splice(k, 1);
    return k < 0;
  });
  return lost.map((s, n) => {
    const at = lost.length === 1 && left.length === 1 ? left[0] : undefined;
    return {
      key: `name:${n}:${s.text}`, kind: "name", blocking: true,
      message: at ? `“${at.text}” was translated or changed. It must stay “${s.text}”.` : `“${s.text}” must be in the target, unchanged.`,
      fix: at ? () => ({ text: line.target.slice(0, at.start) + s.text + line.target.slice(at.end), change: `“${at.text}” to “${s.text}”` }) : null,
    };
  });
}

export const checkLine = perLine((b, i): Finding[] => {
  const line = b.lines[i];
  if (!line.target.trim()) return [{ key: "empty", kind: "empty", blocking: true, message: "The target is empty.", fix: null }];
  if (line.target.trim() === line.source.trim() && /\p{L}{3}/u.test(withoutNames(line.source))) {
    return [{ key: "empty", kind: "empty", blocking: true, message: "The target is still the source text.", fix: null }];
  }
  const occurrences = readSource(b, i);
  const unclear = new Map(occurrences.filter((o) => !o.entry).map((o) => [fold(o.term), o]));
  return [
    ...[...unclear].map(([term, o]): Finding => ({
      key: `reading:${term}`, kind: "reading", blocking: true, term, fix: null,
      message: `“${o.term}” can mean ${o.candidates.map((c) => c.reading || c.approved?.base).join(" or ")}. The source does not say which.`,
    })),
    ...termFindings(b, line, occurrences),
    ...numberFaults(line.source, line.target, b.locale).map((x, n): Finding => ({
      key: `number:${n}`, kind: "number", blocking: x.missing, message: x.message,
      fix: x.missing && x.at && x.source ? (): Edit => {
        const to = formatNumber(x.source!.value!, x.source!.scale, b.locale);
        return { text: line.target.slice(0, x.at!.start) + to + line.target.slice(x.at!.end), change: `“${x.at!.text}” to “${to}”` };
      } : null,
    })),
    ...nameFindings(line),
    ...styleFaults(line.target, b.locale).map((x, n): Finding => ({ key: `style:${n}`, kind: "style", blocking: true, message: x.message, fix: x.fix })),
  ];
});

/** Keeping a finding holds for this wording only: edit the line or change the term and it is asked again. */
export const stamp = (line: Line, f: Finding) => `${f.key}\n${f.message}\n${line.target}`;
export const openFindings = (b: Batch, i: number) => checkLine(b, i).filter((f) => f.blocking && !(stamp(b.lines[i], f) in b.lines[i].kept));

const withTarget = (b: Batch, i: number, target: string): Batch => ({ ...b, lines: b.lines.map((l, k) => (k === i ? { ...l, target } : l)) });

/** Applies every rule-made edit, one after the other, and checks again after each. */
export function ruleEdit(b: Batch, i: number): { text: string; changes: string[]; left: Finding[] } {
  let now = b;
  const changes: string[] = [];
  for (let round = 0; round < 20; round++) {
    let edit: Edit | null = null;
    for (const f of openFindings(now, i)) if ((edit = f.fix?.() ?? null) && edit.text !== now.lines[i].target) break; else edit = null;
    if (!edit) break;
    changes.push(edit.change);
    now = withTarget(now, i, edit.text);
  }
  return { text: now.lines[i].target, changes, left: openFindings(now, i) };
}

/** Empty when a model's line may be offered, else the reason it is refused. */
export function acceptModelEdit(b: Batch, i: number, raw: string): string {
  const text = clean(raw).trim();
  const before = b.lines[i].target;
  if (!text) return "the model sent nothing";
  if (text.includes("\n") || text.length > Math.max(before.length, b.lines[i].source.length) * 1.8 + 20) return "the model's text was too long for this line";
  const left = openFindings(withTarget(b, i, text), i).filter((f) => f.kind !== "reading");
  if (left.length) return left[0].message;
  return text === before ? "the model changed nothing" : "";
}
