import type { Cell, Checked, Finding, Gap, Sentence } from "./api";

export const STAT: Record<string, string> = { n: "Patients", N: "In the group", pct: "Percent", mean: "Mean", se: "Standard error", sd: "Standard deviation", diff: "Difference", ci_low: "CI, lower", ci_high: "CI, upper", p: "p-value" };
export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const list = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

const forPerson = (s: Sentence) => s.level === "unclear" || s.level === "none";
/** Sentences for a person that nobody has marked as checked yet. */
const waiting = (c: Checked, seen: Set<string>) => c.sentences.filter((s) => forPerson(s) && !seen.has(s.text)).length;
export const ready = (c: Checked, seen: Set<string>) => c.sentences.length > 0 && !c.count.wrong && !c.left_out.length && !waiting(c, seen);

export function verdict(c: Checked, seen: Set<string> = new Set()): string {
  if (!c.sentences.length) return "There is no text to check.";
  const { wrong, ok } = c.count;
  const open = waiting(c, seen);
  if (ready(c, seen)) {
    const mine = c.sentences.length - ok;
    return `${plural(ok, "sentence")} ${ok === 1 ? "agrees" : "agree"} with the tables${mine ? `, you checked ${mine} yourself` : ""}, and no required result is missing.`;
  }
  const gaps = gapRows(c.left_out).length;
  return [
    wrong ? `${wrong} of ${plural(c.sentences.length, "sentence")} ${wrong === 1 ? "goes" : "go"} against the tables` : "",
    open ? `${wrong ? open : plural(open, "sentence")} ${open === 1 ? "needs" : "need"} a person` : "",
    gaps ? `${plural(gaps, "required result")} ${gaps === 1 ? "is" : "are"} missing` : "",
  ].filter(Boolean).join(", ") + ".";
}

export function gapRows(gaps: Gap[]): { measure: string; arms: string[]; text: string }[] {
  const by = new Map<string, Gap[]>();
  for (const g of gaps) by.set(g.measure, [...(by.get(g.measure) ?? []), g]);
  return [...by].map(([measure, gs]) => ({ measure, arms: gs.map((g) => g.arm), text: gs.map((g) => `${g.arm}: ${g.text}`).join("; ") }));
}

export type Piece = { text: string; level?: Finding["level"] };

/** Cuts a sentence at its findings. Positions come from Python, which counts characters and not UTF-16 units. */
export function pieces(s: Sentence): Piece[] {
  const chars = Array.from(s.text);
  const rank = { ok: 1, unclear: 2, wrong: 3 };
  const at: (Finding["level"] | undefined)[] = chars.map(() => undefined);
  for (const f of s.findings) for (let i = Math.max(0, f.start); i < f.end && i < chars.length; i++) if (!at[i] || rank[f.level] > rank[at[i]!]) at[i] = f.level;
  const out: Piece[] = [];
  chars.forEach((c, i) => {
    const last = out[out.length - 1];
    if (last && last.level === at[i]) last.text += c;
    else out.push({ text: c, level: at[i] });
  });
  return out;
}

export type Grid = { measure: string; visit: string; table: string; population: string; rows: { stat: string; cells: (Cell | undefined)[] }[] };

export function grids(cells: Cell[], arms: string[], measures: string[]): Grid[] {
  const out: Grid[] = [];
  for (const m of measures) {
    const mine = cells.filter((c) => c.measure === m);
    for (const visit of new Set(mine.map((c) => c.visit))) {
      const here = mine.filter((c) => c.visit === visit);
      const stats = Object.keys(STAT).filter((s) => here.some((c) => c.stat === s));
      out.push({ measure: m, visit, table: here[0].table, population: here[0].population, rows: stats.map((stat) => ({ stat, cells: arms.map((a) => here.find((c) => c.arm === a && c.stat === stat)) })) });
    }
  }
  return out;
}

/** Sentences that agreed with the tables before and do not now, with the text unchanged: the tables moved, not the writer. */
export function outdated(before: Checked | null, now: Checked): Set<string> {
  const good = new Set(before?.sentences.filter((s) => s.level === "ok").map((s) => s.text));
  return new Set(now.sentences.filter((s) => s.level === "wrong" && good.has(s.text)).map((s) => s.text));
}

export function record(c: Checked, alpha: number, seen: Set<string> = new Set()): string {
  const word = { ok: "AGREES", wrong: "WRONG", unclear: "FOR A PERSON", none: "FOR A PERSON" };
  return [
    `Section check: ${verdict(c, seen)} Significance level ${alpha}.`, "",
    ...c.sentences.map((s, i) => `${i + 1}. ${forPerson(s) && seen.has(s.text) ? "CHECKED BY A PERSON" : word[s.level]}: ${s.text}\n${[...new Set(s.findings.map((f) => f.text))].map((t) => `   - ${t}`).join("\n") || "   - No number or comparison to check."}`),
    ...gapRows(c.left_out).map((g) => `MISSING: ${g.measure}. ${g.text}`),
  ].join("\n");
}
