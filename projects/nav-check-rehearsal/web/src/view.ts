import type { Outcome, Result, Row } from "./types";

export const PROBLEMS: Outcome[] = ["missed", "passed untested", "false alarm"];

export const LEGEND: Record<Outcome, { mark: string; label: string }> = {
  missed: { mark: "!", label: "Known error missed" },
  "passed untested": { mark: "?", label: "Normal day passed without a test" },
  "false alarm": { mark: "F", label: "False alarm" },
  caught: { mark: "✓", label: "Known error stopped" },
  "error held": { mark: "H", label: "Known error held for a person" },
  "not tested": { mark: "–", label: "Reported as not tested" },
  pass: { mark: "", label: "Normal day, passed" },
  "first day": { mark: "", label: "First day, no move yet" },
};

export const fixed = (n: number | null, digits: number) => (n === null ? "missing" : n.toFixed(digits));
export const bps = (n: number | null) => (n === null ? "cannot be worked out" : `${n > 0 ? "+" : ""}${n.toFixed(1)} bps`);
export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export function grid(rows: Row[]) {
  const days = [...new Set(rows.map((r) => r.nav_date))].sort();
  const funds = new Map<string, { assetClass: string; cells: Map<string, Row> }>();
  for (const r of rows) {
    if (!funds.has(r.fund)) funds.set(r.fund, { assetClass: r.asset_class, cells: new Map() });
    funds.get(r.fund)!.cells.set(r.nav_date, r);
  }
  return { days, funds: [...funds].map(([name, f]) => ({ name, ...f })) };
}

/** Days that need a look, worst kind first. An error that passed because an input was missing leads the list. */
export const problems = (rows: Row[]) =>
  rows.filter((r) => PROBLEMS.includes(r.outcome))
    .sort((a, b) => Number(b.known_error !== null && b.reason === "input missing") -
      Number(a.known_error !== null && a.reason === "input missing") || PROBLEMS.indexOf(a.outcome) - PROBLEMS.indexOf(b.outcome) || a.nav_date.localeCompare(b.nav_date));

export const sameDay = (a: { fund: string; nav_date: string } | null, b: Row) =>
  a !== null && a.fund === b.fund && a.nav_date === b.nav_date;

/** Why a fund-day ended as it did, in one or two sentences. */
export function explain(r: Row): string {
  const gap = r.prior_nav === null || r.nav_per_share === null ? "a NAV" : "a benchmark level";
  const day = r.nav_per_share === null || r.benchmark_level === null ? "for this day" : "for the day before";
  const over = `The difference of ${Math.abs(r.difference_bps ?? 0).toFixed(1)} bps`;
  const tolerance = `the tolerance of ${r.tolerance_bps} bps`;
  if (r.reason === "no prior day") return "This is the fund's first day in the file, so there is no move to test.";
  if (r.reason === "input missing") {
    const told = `The files have no ${gap.replace("a ", "")} ${day}, so there is nothing to compare.`;
    return r.result === "pass"
      ? `${told} In SQL an empty difference is not greater than the tolerance, so the fund passed without a test.`
      : `${told} The check says so, and a person looks at the fund.`;
  }
  if (r.reason === "nav repeated") return "The NAV is the same as on the days before. The check stops it for that reason.";
  if (r.outcome === "caught") return `${over} is more than ${tolerance}. The check stops it.`;
  if (r.outcome === "missed") return `${over} is inside ${tolerance}, so the check lets this error through.`;
  if (r.outcome === "false alarm")
    return `${over} is more than ${tolerance}, but the client's log has no error on this day.` +
      (r.distribution > 0 ? " The fund paid a distribution on this day." : "");
  return `${over} is inside ${tolerance}.`;
}

export type Next = "look" | "apply" | "agree" | "files" | "stuck";

/** The one thing to do next. */
export function nextStep(result: Result, looked: boolean): Next {
  if (result.gate.verdict !== "not ready") return "files";
  if (!looked && result.counts.missed + result.counts.passed_untested > 0) return "look";
  if (result.plan.steps.length) return "apply";
  if (result.gate.questions.some((q) => q.status === "ask")) return "agree";
  return "stuck";
}
