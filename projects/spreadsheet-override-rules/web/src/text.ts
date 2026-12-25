import type { Gap, Rule, Study, Suggestion, Value } from "./api";

export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export function show(v: Value | undefined): string {
  if (v === null || v === undefined || v === "") return "";
  if (typeof v === "number") return v.toLocaleString("en-US", { maximumFractionDigits: Math.abs(v) < 10 ? 3 : 2 });
  return typeof v === "boolean" ? (v ? "TRUE" : "FALSE") : v;
}

/** A suggestion that needs no judgement: nothing speaks against it and the history allows one reading only. */
export const isClear = (s: Suggestion) => !s.breaks.length && !s.against.length && !s.twins.length && !s.gap;

export const key = (row: number, column: string) => `${row}|${column}`;

export function open(s: Study, decided: Record<string, string>) {
  return s.wrong.filter((w) => w.gaps.some((g) => !decided[key(w.row, g.column)]));
}

export function headline(s: Study): string {
  const off = s.total - s.before;
  return off ? `Rebuild this sheet from its formulas and ${off} of ${plural(s.total, "row")} come out different.`
    : `Nobody typed over a formula ${Object.keys(s.unread).length ? "in the columns this page can read" : "in this sheet"}. An app built from the formulas gives the same rows.`;
}

/** What the page says about one cell of a formula column. formula: what the formula gives when someone typed over it. */
export function explain(kept: Value, formula: Value | undefined, gap: Gap | undefined, settled: boolean): string {
  const said = (v: Value) => show(v) || "empty";
  const end = settled ? " A person settled it." : "";
  if (formula === undefined)
    return gap ? `Kept: ${said(kept)}, as the formula gives. A rule makes the new app say ${said(gap.app)}.${end}` : `Kept: ${said(kept)}. That is what the formula gives.`;
  const start = `Kept: ${said(kept)}. The formula gives ${said(formula)}.`;
  if (!gap) return `${start} A rule in the app explains it.`;
  return start + (show(gap.app) === show(formula) ? end || " No rule explains it yet." : ` With the rules the new app says ${said(gap.app)}.${end}`);
}

export function withLimit(rule: Rule, limit: number): Rule {
  return { ...rule, when: rule.when.map((w) => (w[1] === "is" ? w : [w[0], w[1], limit])) };
}

export const FATE: Record<string, string> = {
  mistake: "Typing mistake. The app's value is right",
  once: "Right but a one-off. The app must let a person enter it with a reason",
};

/** The page people sign before the first user sees the app. */
export function ruleSheet(s: Study, decided: Record<string, string>, name: string, refused: string[] = []): string {
  const lines = [`Rules for the app that replaces ${name}, sheet ${s.sheet}`, "",
    ...s.columns.filter((c) => c.formula).map((c) => `${c.title}: ${c.formula}`), "",
    "Rules on top of the formulas. For each column the first one that fits wins."];
  lines.push(...(s.rules.length ? s.rules.map((r, i) => `${i + 1}. ${r.words}. (${r.used ? plural(r.used, "past row") : "no past row, decided by a person"})`) : ["None yet."]));
  lines.push("", `Replay: ${s.right} of ${s.total} past rows come out as people kept them. Formulas alone: ${s.before}.`);
  const gaps = s.wrong.flatMap((w) => w.gaps.map((g) => ({ ...g, row: w.row })));
  if (refused.length) lines.push("", "Looked at, and not a rule", ...refused.map((w) => `${w}.`));
  if (s.questions.length) lines.push("", "Questions the past rows cannot answer. Until someone does, the rule that comes first wins.",
    ...s.questions.map((q) => `OPEN: ${q.words}. No past row had both. ${q.target} is then ${q.first}.`));
  if (!s.rules.length && s.suggestions.length && gaps.length) return [...lines, "", `${plural(gaps.length, "cell")} still ${gaps.length === 1 ? "differs" : "differ"}. Add rules first.`].join("\n");
  if (gaps.length) lines.push("", "Rows that still differ");
  for (const g of gaps.slice(0, 50))
    lines.push(`Row ${g.row}, ${g.column}: kept ${show(g.kept) || "empty"}, app says ${show(g.app) || "empty"}. ` +
      `${FATE[decided[key(g.row, g.column)]] ?? "OPEN, ask the person who typed it"}.`);
  if (gaps.length > 50) lines.push(`and ${gaps.length - 50} more`);
  return lines.join("\n");
}
