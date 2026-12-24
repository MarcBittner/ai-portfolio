import { candidates } from "./advise";
import { parsePlan } from "./importers";
import { type Move, moveKey, type Plan } from "./model";
import { sample } from "./sample";

export interface State { plan: Plan; applied: Move[]; ruledOut: string[]; own: boolean }
export const fresh = (): State => ({ plan: sample(), applied: [], ruledOut: [], own: false });
export const KEY = "review-plan-1";

/** Agreed moves that still act on something after the plan was edited. */
export function liveMoves(plan: Plan, moves: Move[]): Move[] {
  const change = (id: string) => plan.changes.find((c) => c.id === id);
  const person = (id: string) => plan.people.find((p) => p.id === id);
  return moves.filter((m) => {
    switch (m.kind) {
      case "order": return true;
      case "back": return !!change(m.change)?.missing.length;
      case "stop": return change(m.change)?.promise === null;
      case "hold": return plan.promises.some((p) => p.id === m.promise && !p.must);
      case "hand": return !!person(m.to) && plan.repairs.some((r) => r.id === m.repair && r.holder !== m.to);
      case "pair": return !!person(m.owner)?.owns.includes(m.area) && person(m.learner)?.owns.includes(m.area) === false;
      default: return false;
    }
  });
}

/** Moves the manager ruled out, as far as this week still offers them. */
export function liveRules(plan: Plan, ruledOut: string[]): string[] {
  const offered = new Set(candidates(plan).map(moveKey));
  return [...new Set(ruledOut)].filter((k) => offered.has(k));
}

export const save = (s: State): string => JSON.stringify(s);
export function restore(raw: string | null): State {
  try {
    const s = JSON.parse(raw ?? "") as State;
    const plan = parsePlan(s.plan);
    if (!plan.ok || !Array.isArray(s.applied) || !Array.isArray(s.ruledOut)) return fresh();
    if (liveMoves(plan.plan, s.applied).length !== s.applied.length) return fresh();
    return { plan: plan.plan, applied: s.applied, ruledOut: s.ruledOut.map(String), own: s.own === true };
  } catch {
    return fresh();
  }
}
