import { parseContract, parseHistory, parseReport } from "./parse";
import type { Contract, Problem, ReportRow, Ticket } from "./types";

export interface Inputs {
  contract: string;
  history: string;
  report: string;
}

export interface Loaded {
  contract: Contract | null;
  history: Map<string, Ticket>;
  report: ReportRow[];
  problems: Problem[];
  notes: string[];
}

/** Reads the three files. `contract` is null when they cannot support a review at all. */
export function load(inputs: Inputs): Loaded {
  const contract = parseContract(inputs.contract);
  const history = parseHistory(inputs.history);
  const report = parseReport(inputs.report);
  const problems = [...contract.problems, ...history.problems, ...report.problems];
  const notes: string[] = [];
  if (history.ignored) notes.push(`${history.ignored} history rows about fields this review does not use were skipped.`);
  const known = new Set(contract.value?.providers.map((p) => p.name));
  if (contract.value) {
    const strangers = [...new Set(report.value.map((r) => r.provider).filter((p) => !known.has(p)))];
    for (const name of strangers) problems.push({ source: "report", line: null, message: `"${name}" is not a provider in the contract, so its rows are left out.` });
    for (const p of contract.value.providers) {
      if (!report.value.some((r) => r.provider === p.name)) problems.push({ source: "report", line: null, message: `No rows for ${p.name}. Every ticket it resolved counts as left out of its report.` });
      const without = report.value.filter((r) => r.provider === p.name && !p.levels[r.level]);
      if (without.length) notes.push(`${without.length} rows of ${p.name} have a priority without a target in its contract and are not counted.`);
    }
  }
  if (!history.value.size && !history.problems.length) problems.push({ source: "history", line: null, message: "The ticket history is empty." });
  if (!report.value.length && !report.problems.length) problems.push({ source: "report", line: null, message: "The provider report is empty." });
  const usable = history.value.size > 0 && report.value.length > 0;
  return { contract: usable ? contract.value : null, history: history.value, report: report.value, problems, notes };
}
