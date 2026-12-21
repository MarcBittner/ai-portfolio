import type { Canonical } from "./types.js";

export type Flag = { rule: string; weight: number; evidence: string };
export type Review = { score: number; verdict: "clear" | "review" | "hold"; flags: Flag[] };

const EDITORS = /photoshop|canva|gimp|pixlr|illustrator|word|preview/i;
const day = (s: string) => Date.parse(s.slice(0, 10));

export function reviewDocs(app: Canonical, reusedHashes: Map<string, string>): Review {
  const flags: Flag[] = [];
  const stubs = app.docs.filter((d) => d.kind === "paystub");
  for (const d of app.docs) {
    if (d.gross !== undefined && d.deductions !== undefined && d.net !== undefined && Math.abs(d.gross - d.deductions - d.net) > 1)
      flags.push({ rule: "arithmetic", weight: 50, evidence: `${d.kind} shows gross ${d.gross} minus deductions ${d.deductions}, which is ${d.gross - d.deductions}, but net says ${d.net}` });
    if (EDITORS.test(d.tool))
      flags.push({ rule: "editor-metadata", weight: 40, evidence: `${d.kind} was last saved by ${d.tool}, not by a payroll or bank system` });
    else if (day(d.modified) > day(d.created))
      flags.push({ rule: "modified-after-issue", weight: 15, evidence: `${d.kind} was modified ${Math.round((day(d.modified) - day(d.created)) / 864e5)} day(s) after it was created` });
    const other = reusedHashes.get(d.hash);
    if (other) flags.push({ rule: "reused-document", weight: 60, evidence: `${d.kind} file ${d.hash} was already submitted by ${other}` });
  }
  const top = Math.max(0, ...stubs.map((d) => d.gross ?? 0));
  if (stubs.length && app.monthlyIncome > top * 1.25)
    flags.push({ rule: "income-mismatch", weight: 35, evidence: `stated income ${app.monthlyIncome} a month is more than 125% of the highest pay stub gross ${top}` });
  if (!stubs.length) flags.push({ rule: "no-income-proof", weight: 20, evidence: "no pay stub was attached" });
  const score = Math.min(100, flags.reduce((s, f) => s + f.weight, 0));
  return { score, flags, verdict: score >= 60 ? "hold" : score >= 25 ? "review" : "clear" };
}
