import { forecast } from "./forecast.js";
import type { Milestone, Plan } from "./types.js";

export class PlanError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export function checkPlan(m: Milestone, changes: string[]): void {
  for (const id of changes) {
    const item = m.items.find((i) => i.id === id);
    if (!item) throw new PlanError(422, `There is no item "${id}" in this milestone.`);
    if (item.kind === "compliance") {
      throw new PlanError(422, `"${item.name}" is a legal requirement (accessibility or student privacy). It cannot be traded for a date.`);
    }
    if (item.kind === "core" && !item.lean) {
      throw new PlanError(422, `"${item.name}" is core: the release does not work without it, and there is no smaller version.`);
    }
    if (item.kind === "core") continue;
    const needing = m.items.filter((i) => i.needs.includes(id) && !changes.includes(i.id));
    if (needing.length) {
      throw new PlanError(409, `Cannot defer "${item.name}" alone: ${needing.map((i) => `"${i.name}"`).join(", ")} is built on it. Defer that first.`);
    }
  }
}

export const valueLost = (m: Milestone, changes: string[]) =>
  m.items.filter((i) => changes.includes(i.id)).reduce((sum, i) => sum + i.value - (i.lean?.value ?? 0), 0);

/** The allowed cut that loses the least value and still lands the date in 85 of 100 runs. */
export function smallestCut(m: Milestone, plan: Plan): { changes: string[]; tried: number } | null {
  const open = m.items.filter((i) => i.kind === "optional" || i.lean);
  const candidates: string[][] = [];
  for (let mask = 0; mask < 1 << open.length; mask++) {
    const changes = open.filter((_, n) => mask & (1 << n)).map((i) => i.id);
    try { checkPlan(m, changes); } catch { continue; }
    candidates.push(changes);
  }
  candidates.sort((a, b) => valueLost(m, a) - valueLost(m, b) || a.length - b.length);
  const found = candidates.find((changes) => forecast(m, { ...plan, changes }).verdict === "on_track");
  return found ? { changes: found, tried: candidates.length } : null;
}
