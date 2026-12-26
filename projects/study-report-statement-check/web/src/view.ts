import type { Cell, Checked, Finding, Gap, Sentence } from "./api";

export const STAT: Record<string, string> = { n: "Patients", N: "In the group", pct: "Percent", mean: "Mean", se: "Standard error", sd: "Standard deviation", diff: "Difference", ci_low: "CI, lower", ci_high: "CI, upper", p: "p-value" };
export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const list = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

export function verdict(c: Checked): string {
  if (!c.sentences.length) return "There is no text to check.";
  if (c.ready) return `The numbers and comparisons in ${plural(c.sentences.length, "sentence")} agree with the tables, and no required result is missing.`;
  const { wrong, unclear, none } = c.count;
  const open = unclear + none;
  const gaps = gapRows(c.left_out).length;
  return [
    wrong ? `${wrong} of ${plural(c.sentences.length, "sentence")} ${wrong === 1 ? "goes" : "go"} against the tables` : "",
    open ? `${open} ${open === 1 ? "needs" : "need"} a person` : "",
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

export function record(c: Checked, alpha: number): string {
  const word = { ok: "AGREES", wrong: "WRONG", unclear: "FOR A PERSON", none: "FOR A PERSON" };
  return [
    `Section check: ${verdict(c)} Significance level ${alpha}.`, "",
    ...c.sentences.map((s, i) => `${i + 1}. ${word[s.level]}: ${s.text}\n${[...new Set(s.findings.map((f) => f.text))].map((t) => `   - ${t}`).join("\n") || "   - No number or comparison to check."}`),
    ...gapRows(c.left_out).map((g) => `MISSING: ${g.measure}. ${g.text}`),
  ].join("\n");
}
