import { CURRENT_RULES, resolve, type Plan, type Rules } from "./entitlement";
import type { Customer } from "./data";

export interface Change {
  customerId: string;
  from: Plan;
  to: Plan;
  why: string;
}

export interface ReleaseCheck {
  checked: number;
  lose: Change[];
  gain: Change[];
  verdict: "safe" | "hold";
}

export function releaseCheck(customers: Customer[], proposed: Rules, today: string): ReleaseCheck {
  const rank: Record<Plan, number> = { free: 0, pro: 1, teams: 2 };
  const lose: Change[] = [];
  const gain: Change[] = [];
  for (const c of customers) {
    const before = resolve(c.events, today, CURRENT_RULES);
    const after = resolve(c.events, today, proposed);
    if (before.plan === after.plan) continue;
    const change = { customerId: c.id, from: before.plan, to: after.plan };
    if (rank[after.plan] < rank[before.plan]) lose.push({ ...change, why: after.reason });
    else gain.push({ ...change, why: after.reason });
  }
  return { checked: customers.length, lose, gain, verdict: lose.length ? "hold" : "safe" };
}
