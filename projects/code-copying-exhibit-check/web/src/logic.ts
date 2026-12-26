import type { Call, Entry, Finding, Matter, Passage, Result } from "./types";

export const CALLS: Record<Call, string> = {
  copied: "Copied", public: "From a public source", before: "Accused side had it already", thin: "Too thin", nothing: "No match",
};
export const LANGUAGES: Record<string, string> = {
  java: "Java", csharp: "C#", cpp: "C++", javascript: "JavaScript or TypeScript", python: "Python", sql: "SQL",
};
export const EMPTY: Matter = {
  language: "java", access: "", min_run: 25, marks_needed: 2, whose: "ours", ours: [], theirs: [], public: [], entries: [],
};

/** Work kept by the browser, or null when it is not in the form this page writes. */
export function usable(kept: Matter | null): Matter | null {
  const good = kept && [kept.ours, kept.theirs, kept.public, kept.entries].every(Array.isArray) && kept.language in LANGUAGES;
  return good ? kept : null;
}

export const isOpen = (f: Finding) => f.status === "narrow" || f.status === "remove" || f.status === "restore";
export const lines = ([a, b]: [number, number]) => (a === b ? `line ${a}` : `lines ${a}–${b}`);
export const percent = (n: number, of: number) => (of ? Math.round((100 * n) / of) : 0);

export function change(m: Matter, id: string, part: Partial<Entry>): Matter {
  return { ...m, entries: m.entries.map((e) => (e.id === id ? { ...e, ...part } : e)) };
}

export function follow(m: Matter, f: Finding): Matter {
  const e = m.entries.find((x) => x.id === f.id);
  if (!e || !f.fix) return m;
  return change(m, f.id, {
    call: f.fix.call,
    ours: f.fix.ours ? { ...e.ours, lines: f.fix.ours } : e.ours,
    theirs: f.fix.theirs ? { ...e.theirs, lines: f.fix.theirs } : e.theirs,
  });
}

export function nextId(m: Matter): string {
  return String(1 + Math.max(0, ...m.entries.map((e) => Number(e.id) || 0)));
}

export function addPassage(m: Matter, p: Passage): Matter {
  const span = (r: [number, number][]): [number, number] => [r[0][0], r[r.length - 1][1]];
  return { ...m, entries: [...m.entries, {
    id: nextId(m), what: "", call: "copied", reason: "",
    ours: { file: p.ours.file, lines: span(p.ours.lines) }, theirs: { file: p.theirs.file, lines: span(p.theirs.lines) },
  }] };
}

/** The next thing to settle: a call that would not hold, then a passage that nobody cited. */
export function nextProblem(r: Result, after?: string): string | null {
  const open = [...r.entries.filter(isOpen).map((e) => e.id), ...r.missing];
  if (!open.length) return null;
  const order = [...r.entries.map((e) => e.id), ...r.missing];
  const from = after ? order.indexOf(after) : -1;
  return open.find((id) => order.indexOf(id) > from) ?? open[0];
}

export function verdictLine(r: Result, m: Matter): string {
  if (!m.ours.length || !m.theirs.length) return "Add code for both sides to begin.";
  const bad = r.entries.filter(isOpen).length, gone = r.missing.length;
  const passages = gone === 1 ? "1 shared passage is" : `${gone} shared passages are`;
  if (!bad && !gone) {
    if (r.open.words || r.open.wording) return "The calls hold. The wording is not finished yet.";
    return m.entries.length ? "Yes. Every call holds, and no shared passage is missing." : "No shared passage was found.";
  }
  const calls = `${bad} of ${m.entries.length} calls would not hold`;
  if (!gone) return `Not yet. ${calls}.`;
  return bad ? `Not yet. ${calls}, and ${passages} missing.` : `Not yet. ${gone === 1 ? "1 shared passage is" : `${gone} shared passages are`} not in the exhibit.`;
}

export function status(r: Result, id: string, where: "ours" | "theirs"): Map<number, string> {
  const p = r.passages.find((x) => x.id === id);
  const out = new Map<number, string>();
  if (!p) return out;
  for (const q of r.passages) {
    if (q.ours.file !== p.ours.file || q.theirs.file !== p.theirs.file) continue;
    const side = q[where];
    const rest = q.verdict === "stands" ? "public" : q.verdict;
    for (let n = side.whole[0]; n <= side.whole[1]; n++) if (!out.has(n)) out.set(n, rest);
    if (q.verdict === "stands") for (const [a, b] of side.lines) for (let n = a; n <= b; n++) out.set(n, "stands");
  }
  return out;
}

/** Splits a line so that the shared marks can be shown. */
export function pieces(line: string, marks: string[]): { text: string; mark: boolean }[] {
  const words = marks.filter(Boolean).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!words.length) return [{ text: line, mark: false }];
  const re = new RegExp(`(?<![\\w.])(${words.join("|")})(?!\\w)`, "g");
  const out: { text: string; mark: boolean }[] = [];
  let at = 0;
  for (const m of line.matchAll(re)) {
    if (m.index > at) out.push({ text: line.slice(at, m.index), mark: false });
    out.push({ text: m[0], mark: true });
    at = m.index + m[0].length;
  }
  if (at < line.length || !out.length) out.push({ text: line.slice(at), mark: false });
  return out;
}

export function markWords(p: Passage, side: 0 | 1): string[] {
  return p.marks.flatMap((m) => {
    if (m.kind === "swap") return m.items.map((x) => x.split(" → ")[side]);
    return ["numbers", "names", "typo", "texts"].includes(m.kind) ? m.items : [];
  });
}
