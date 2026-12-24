import type { Check, Count, Finding, Problem, Release } from "./types";

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export const shown = (n: number | null) => (n === null ? "withheld" : String(n));

export type Tone = "hold" | "ready" | "released" | "busy";

export function headline(check: Check | null, release: Release | null, problem: Problem | null): { tone: Tone; text: string } {
  if (problem) return { tone: "hold", text: "This delivery cannot be checked yet" };
  if (!check) return { tone: "busy", text: "Checking the delivery" };
  if (release?.status === "released") return { tone: "released", text: "Released into the research environment" };
  if (release?.status === "stopped")
    return { tone: "hold", text: `Release stopped: ${plural(release.survivors.length, "note")} may still identify a patient` };
  const open = check.findings.filter((f) => f.state === "open").length;
  if (open) return { tone: "hold", text: `Do not release yet: ${plural(open, "point")} ${open === 1 ? "breaks" : "break"} what was signed` };
  return { tone: "ready", text: "Ready for the release run" };
}

/** Names a quicker way that was turned down, because that is the one people will ask about. */
function rejected(check: Check): string {
  const quick = Object.values(check.options).flat().find((o) => o.days < check.plan.days && !o.enough);
  return quick ? ` "${quick.label}" would take ${plural(quick.days, "working day")}, but: ${quick.why}` : "";
}

export function advice(check: Check, need: number): string {
  const { plan, best } = check;
  const size = (b: typeof plan) => (b.eligible === null ? `a group under ${check.smallest}` : `${b.eligible} eligible patients`);
  const mine = `${plural(plan.days, "working day")} to release, ${size(plan)} against ${need} needed.`;
  if (!best.enough) return `${mine} No plan reaches the number the study needs. ${plan.why}`;
  if (check.is_best) return `${mine} This is the fastest plan that still answers the study.${rejected(check)}`;
  return `${mine} ${plan.enough ? "" : `${plan.why} `}The recommended plan: ${plural(best.days, "working day")}, ${size(best)}.`;
}

/** The open points one button can settle, grouped so that all Terraform edits are one step. */
export function steps(findings: Finding[]) {
  const open = findings.filter((f) => f.state === "open");
  return {
    terraform: open.filter((f) => f.kind === "terraform"),
    paper: open.filter((f) => f.kind === "paper"),
    resend: open.filter((f) => f.kind === "resend"),
    edit: open.filter((f) => f.kind === "edit"),
  };
}

export const barWidth = (left: number | null, count: Count) =>
  left === null || !count.total ? 0 : Math.max((left / count.total) * 100, left ? 1 : 0);
