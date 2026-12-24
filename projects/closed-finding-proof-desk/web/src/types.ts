export type FileName = "tickets" | "scans" | "assets" | "exceptions" | "retests";
export type Files = Record<FileName, string>;
export type Policy = { critical: number; high: number; medium: number; low: number; kev: number; exception_days: number };
export type Question = { files: Files; as_of: string; policy: Policy; scope: "critical_kev" | "all" };
export type Sample = { files: Files; rescan: { scans: string; retests: string }; as_of: string; policy: Policy };

export type Rate = { met: number; total: number; pct: number | null };
export type Step = Rate & { key: string; label: string; tickets: string[] };
export type Verdict = "proven" | "still_there" | "no_proof" | "open" | "accepted" | "bad_exception" | "false_positive";
export type Finding = {
  key: string; ticket: string; tickets: string[]; asset: string; team: string; pci: boolean; vuln: string;
  title: string; severity: string; ticket_severity: string; kev: boolean; check: string; claim: string;
  verdict: Verdict; cause: string | null; outcome: "on_time" | "late" | "overdue" | "not_due" | "unproven" | "excluded";
  days_over: number; first_seen: string; due: string; why: string; action: string;
  timeline: { date: string; what: string; tone: string }[];
};
export type Result = {
  as_of: string; scope: string; reported: Rate; proven: Rate; steps: Step[]; findings: Finding[];
  teams: { team: string; reopen: number; unproven: number; overdue: number; late: number }[];
  plan: { action: string; team: string; settles: number; kev: number; critical: number; tickets: string[] }[];
  coverage: { days: number; live: number; covered: number; silent: string[]; unlisted: string[] };
};
export type Note = { text: string; source: "model" | "rules"; label: string; detail: string };
