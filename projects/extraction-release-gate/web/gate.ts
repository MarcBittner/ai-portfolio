import { FIELDS, type Answer, type Doc, type Field, type Run } from "./data.ts";

export interface Flag { code: "missing" | "citation" | "number" | "period" | "sum"; text: string }
export interface Cell { doc: string; field: Field; answer: Answer; flags: Flag[]; correct: boolean }
export interface Score { total: number; correct: number; caught: number; silent: number; extra: number; cells: Cell[] }

export function scaleOf(docText: string): number {
  return /in thousands/i.test(docText) ? 1000 : /in millions/i.test(docText) ? 1000000 : 1;
}

export function numbersIn(quote: string, docScale: number): number[] {
  const out: number[] = [];
  for (const m of quote.matchAll(/\$\s?(\d[\d,]*(?:\.\d+)?)(\s*(?:million|thousand))?/gi)) {
    const unit = (m[2] ?? "").trim().toLowerCase();
    const scale = unit === "million" ? 1000000 : unit === "thousand" ? 1000 : docScale;
    out.push(Math.round(Number(m[1]!.replace(/,/g, "")) * scale));
  }
  return out;
}

const lineOf = (text: string, quote: string) => text.split("\n").find((l) => l.includes(quote)) ?? quote;

export function checkDoc(doc: Doc, answers: Partial<Record<Field, Answer>>): Record<Field, Flag[]> {
  const flags = Object.fromEntries(FIELDS.map((f) => [f, [] as Flag[]])) as Record<Field, Flag[]>;
  for (const f of FIELDS) {
    const got = answers[f];
    if (!got || got.value === null || !Number.isFinite(got.value)) {
      flags[f].push({ code: "missing", text: "No value was returned." });
      continue;
    }
    if (!got.quote || !doc.text.includes(got.quote)) {
      flags[f].push({ code: "citation", text: "The quoted words are not in the document." });
      continue;
    }
    if (!numbersIn(got.quote, scaleOf(doc.text)).includes(got.value))
      flags[f].push({ code: "number", text: "The value is not a number the quote states (check the units)." });
    const line = lineOf(doc.text, got.quote);
    const sentence = line.split(/(?<=\.)\s+/).find((s) => s.includes(got.quote)) ?? got.quote;
    if (/\b(budget|forecast|prior year)\b/i.test(sentence.replace(/\(prior year:[^)]*\)/i, "")))
      flags[f].push({ code: "period", text: "The quote comes from a budget, forecast or prior-year figure." });
  }
  const [r, c, g] = [answers.revenue?.value, answers.cogs?.value, answers.grossMargin?.value];
  if (typeof r === "number" && typeof c === "number" && typeof g === "number" && Math.abs(r - c - g) > Math.max(1, Math.abs(r) * 0.001))
    for (const f of ["revenue", "cogs", "grossMargin"] as Field[])
      flags[f].push({ code: "sum", text: "Revenue minus cost of goods does not equal gross margin." });
  return flags;
}

export function scoreRun(docs: Doc[], run: Run): Score {
  const cells: Cell[] = [];
  for (const doc of docs) {
    const answers = run[doc.id] ?? {};
    const flags = checkDoc(doc, answers);
    for (const field of FIELDS) {
      const answer = answers[field] ?? { value: null, quote: "" };
      cells.push({ doc: doc.id, field, answer, flags: flags[field], correct: answer.value === doc.truth[field] });
    }
  }
  return {
    cells,
    total: cells.length,
    correct: cells.filter((c) => c.correct).length,
    caught: cells.filter((c) => !c.correct && c.flags.length).length,
    silent: cells.filter((c) => !c.correct && !c.flags.length).length,
    extra: cells.filter((c) => c.correct && c.flags.length).length,
  };
}

export interface Verdict { ship: boolean; reasons: string[] }

export function gate(current: Score, candidate: Score, maxSilent: number): Verdict {
  const reasons: string[] = [];
  if (candidate.silent > maxSilent)
    reasons.push(`${candidate.silent} wrong value(s) would pass every check and reach the client. The limit is ${maxSilent}.`);
  const broke = candidate.cells.filter((c, i) => !c.correct && current.cells[i]!.correct);
  if (broke.length)
    reasons.push(`${broke.length} figure(s) the current prompt reads correctly are now wrong.`);
  if (candidate.correct < current.correct) reasons.push("Fewer figures are correct than with the current prompt.");
  return { ship: reasons.length === 0, reasons };
}

export function toCsv(docs: Doc[], score: Score, fixes: Record<string, number>): string {
  const rows = ["company,field,value,status"];
  for (const c of score.cells) {
    const fix = fixes[`${c.doc}.${c.field}`];
    const status = fix !== undefined ? "reviewed by a person" : c.flags.length ? "held for review" : "passed checks";
    const value = fix !== undefined ? fix : c.flags.length ? "" : c.answer.value;
    rows.push(`"${docs.find((d) => d.id === c.doc)!.name}",${c.field},${value ?? ""},${status}`);
  }
  return rows.join("\n") + "\n";
}
