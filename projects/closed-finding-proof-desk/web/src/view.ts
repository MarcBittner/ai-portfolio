import type { Finding, Result } from "./types";

export function addRows(csv: string, more: string): string {
  const rows = more.trimEnd().split("\n").slice(1);
  return [csv.trimEnd(), ...rows].join("\n") + "\n";
}

export function status(f: Pick<Finding, "verdict" | "outcome">): { label: string; tone: string } {
  if (f.verdict === "still_there") return { label: "Still there", tone: "bad" };
  if (f.verdict === "bad_exception") return { label: "Exception fails", tone: "bad" };
  if (f.verdict === "no_proof") return { label: "No proof", tone: "warn" };
  if (f.verdict === "accepted") return { label: "Accepted", tone: "plain" };
  if (f.verdict === "false_positive") return { label: "Confirmed not real", tone: "plain" };
  if (f.verdict === "open")
    return f.outcome === "overdue" ? { label: "Open, past due", tone: "bad" } : { label: "Open", tone: "plain" };
  return f.outcome === "late" ? { label: "Fixed late", tone: "warn" } : { label: "Proven fixed", tone: "good" };
}

export function lateness(f: Pick<Finding, "verdict" | "outcome" | "days_over">): string {
  if (f.days_over <= 0) return "";
  const days = f.days_over === 1 ? "1 day" : `${f.days_over} days`;
  if (f.outcome === "late") return `${days} late`;
  return f.verdict === "no_proof" ? `due ${days} ago` : `${days} past due`;
}

export const validDays = (text: string) => /^\d{1,3}$/.test(text) && Number(text) >= 1 && Number(text) <= 730;
export const validDate = (text: string) => /^20\d\d-\d\d-\d\d$/.test(text);

export const needsAction = (f: Finding) =>
  f.verdict === "still_there" || f.verdict === "bad_exception" || f.verdict === "no_proof" || f.outcome === "overdue";

export function changes(before: Result, after: Result): { ticket: string; from: string; to: string }[] {
  const old = new Map(before.findings.map((f) => [f.key, status(f).label]));
  return after.findings.flatMap((f) => {
    const from = old.get(f.key);
    const to = status(f).label;
    return from && from !== to ? [{ ticket: f.ticket, from, to }] : [];
  });
}

export function headlineAdvice(r: Result): string {
  const count = (test: (f: Finding) => boolean) => r.findings.filter(test).length;
  const parts = [
    [count((f) => f.verdict === "no_proof"), "closed with no proof"],
    [count((f) => f.verdict === "still_there"), "closed but still there"],
    [count((f) => f.verdict === "bad_exception"), "on an exception that does not hold"],
    [count((f) => f.verdict === "open" && f.outcome === "overdue"), "open past due"],
  ]
    .filter(([n]) => n)
    .map(([n, what]) => `${n} ${what}`)
    .join(", ");
  const { pct } = r.proven;
  const reported = r.reported.pct;
  if (pct === null) return "Nothing is closed or past due yet, so there is no rate to report.";
  const lead = reported !== null && reported > pct ? `Do not report ${reported}%.` : `${pct}% holds up on the evidence.`;
  return parts ? `${lead} Behind it: ${parts}.` : lead;
}

export function problems(body: unknown): string[] {
  const b = body as { problems?: string[]; detail?: { loc: (string | number)[]; msg: string }[] } | null;
  if (b?.problems) return b.problems;
  if (Array.isArray(b?.detail)) return b.detail.map((d) => `${d.loc.slice(1).join(".")}: ${d.msg}`);
  return ["The server could not answer that."];
}
