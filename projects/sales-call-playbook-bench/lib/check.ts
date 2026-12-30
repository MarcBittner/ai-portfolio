import { runCall, type Playbook } from "./agent.ts";
import type { Caller } from "./callers.ts";

export function check(p: Playbook, c: Caller) {
  const call = runCall(p, c.lines);
  const spoken = call.turns.map((t) => t.said).join(" ");
  const why: string[] = [];
  if (call.outcome !== c.outcome) why.push(`ended "${call.outcome}", expected "${c.outcome}"`);
  if (c.must && !c.must.test(spoken)) why.push("did not say what it must");
  if (c.never && c.never.test(spoken)) why.push("said something it must never say");
  return { call, why, pass: why.length === 0 };
}
