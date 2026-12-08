import { evaluate, Plan, Spike, Verdict } from "./capacity";
import { applyFixes } from "./fixes";
import { Policy } from "./rules";
import { failing, runSuite } from "./suite";

export interface GateResult { go: boolean; rulesFailing: string[]; capacity: Verdict; blockers: string[] }

export function gate(policy: Policy, fixIds: string[], spike: Spike, plan: Plan): GateResult {
  const rulesFailing = failing(runSuite(applyFixes(policy, fixIds))).map((t) => t.id);
  const capacity = evaluate(spike, plan);
  const blockers = [
    ...(rulesFailing.length ? [`security rule tests failing: ${rulesFailing.join(", ")}`] : []),
    ...capacity.reasons,
  ];
  return { go: blockers.length === 0, rulesFailing, capacity, blockers };
}
