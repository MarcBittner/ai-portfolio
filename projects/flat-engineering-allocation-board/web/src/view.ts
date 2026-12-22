import type { Forecast, Plan } from "./types";

export function headline(f: Forecast): string {
  const late = f.total - f.on_track;
  const base = late ? `${late} of ${f.total} initiatives will miss their date.` : `All ${f.total} initiatives make their date.`;
  return f.idle_lanes ? `${base} ${f.idle_lanes} agent lanes are waiting on engineer review.` : base;
}

export function move(plan: Plan, person: string, to: string): Plan {
  return { ...plan, people: { ...plan.people, [person]: to } };
}

export function setLanes(plan: Plan, id: string, n: number, max: number): Plan {
  return { ...plan, lanes: { ...plan.lanes, [id]: Math.min(max, Math.max(0, n)) } };
}
