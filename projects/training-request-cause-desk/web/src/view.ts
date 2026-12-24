import type { Assessment, Decision, Option, Queue, Status } from "./types";

export const DECISION: Record<Decision, { tag: string; tone: string }> = {
  build: { tag: "Build", tone: "go" },
  practice: { tag: "Build smaller", tone: "go" },
  job_aid: { tag: "Job aid instead", tone: "go" },
  fix_then_build: { tag: "Fix first, then build", tone: "wait" },
  fix: { tag: "Fix, do not build", tone: "stop" },
  not_ready: { tag: "Not ready", tone: "wait" },
  no_gap: { tag: "No gap", tone: "stop" },
};
export const STATUS: Record<Status, { mark: string; tag: string }> = {
  shown: { mark: "●", tag: "Closes the gap" },
  ruled_out: { mark: "✕", tag: "Ruled out" },
  unsettled: { mark: "◐", tag: "Not settled" },
  tangled: { mark: "⧉", tag: "Cannot be told apart" },
  not_tested: { mark: "○", tag: "Not measured" },
};
export const CAUSE: Record<string, string> = {
  course: "Last course", skill: "Skill", tool: "Tool or process", guidance: "Guidance and feedback", time: "Workload",
  goals: "Goals and rewards",
};

export const pct = (x: number) => `${x.toFixed(1).replace(/\.0$/, "")}%`;
export const pts = (x: number) => x.toFixed(1).replace(/\.0$/, "").replace(/^-0$/, "0");
export const points = (x: number) => { const n = pts(Math.abs(x)); return `${n} point${n === "1" ? "" : "s"}`; };
export const num = (x: number) => Math.round(x).toLocaleString("en-US");
export const money = (x: number) => `$${Number(x.toPrecision(2)).toLocaleString("en-US")}`;

const RANK: Record<Status, number> = { shown: 0, tangled: 1, unsettled: 2, ruled_out: 3, not_tested: 4 };
/** The sponsor's course stays on top, then causes from the strongest to the ones nobody measured. */
export const inOrder = (options: Option[]) =>
  [...options].sort((a, b) => Number(b.key === "course") - Number(a.key === "course") || RANK[a.status] - RANK[b.status]
    || b.closes - a.closes || (b.said_for - a.said_for));

export function scale(a: Assessment) {
  const drawn = a.options.filter((o) => o.like_yes !== null || o.high > 0);
  const min = Math.min(0, ...drawn.map((o) => o.low));
  const max = Math.max(a.gap, 1, ...drawn.map((o) => o.high)) * 1.04;
  return { min, max, at: (x: number) => (100 * (x - min)) / (max - min) };
}

export function place(q: Queue, id: string): string {
  const a = q.assessments.find((x) => x.id === id)!, item = q.items.find((x) => x.id === id)!;
  if (a.held) return `${num(a.design_hours)} h after the fix`;
  if (!item.hours) return "0 h";
  return item.fits ? `${num(item.hours)} h, fits` : `${num(item.hours)} h, waits`;
}

export function said(o: Option): string {
  if (!o.said_for && !o.said_against) return "";
  const parts = [];
  if (o.said_for) parts.push(`Interviews: ${o.said_for} ${o.said_for === 1 ? "statement says" : "statements say"} this is a cause`);
  if (o.said_against) parts.push(`${o.said_for ? "" : "Interviews: "}${o.said_against} ${o.said_against === 1 ? "says" : "say"} it is not`);
  return parts.join(", ");
}
