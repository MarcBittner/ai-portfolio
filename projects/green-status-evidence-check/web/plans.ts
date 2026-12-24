// The open team and every plan live in the page address, so reload, back and a copied link all keep them.
import type { Plan } from "../src/types.js";

export type Plans = Record<string, Plan>;
export interface View { team?: string; plans: Plans }

const EMPTY: Plan = { changes: [], platformSlipped: false };
export const planOf = (plans: Plans, id: string): Plan => plans[id] ?? EMPTY;

export function readView(search: string): View {
  const q = new URLSearchParams(search);
  const plans: Plans = {};
  for (const [key, value] of q) {
    const [, kind, id] = key.match(/^(cut|slip)-([a-z]+)$/) ?? [];
    if (kind === "cut") plans[id] = { ...planOf(plans, id), changes: value.split(".").filter(Boolean) };
    if (kind === "slip") plans[id] = { ...planOf(plans, id), platformSlipped: true };
  }
  return { team: q.get("team") ?? undefined, plans };
}

export function writeView({ team, plans }: View): string {
  const q = new URLSearchParams();
  if (team) q.set("team", team);
  for (const [id, plan] of Object.entries(plans)) {
    if (plan.changes.length) q.set(`cut-${id}`, plan.changes.join("."));
    if (plan.platformSlipped) q.set(`slip-${id}`, "1");
  }
  return q.size ? `?${q}` : "/";
}
