import { seed } from "./data";
import { ACTIONS, decide, type Principal } from "./guard";

const WHO: Principal[] = [
  { role: "caregiver", id: "dana", agencyId: "maple" },
  { role: "scheduler", id: "sam", agencyId: "maple" },
  { role: "unknown caller", id: "", agencyId: "" },
];

export const COLUMNS = ["own visit or client", "a coworker's", "another agency's"];

export function matrix() {
  const t = seed();
  // guard-ok: the matrix asks the policy about every visit and returns yes or no only
  const { visits } = t;
  return WHO.flatMap((p) =>
    ACTIONS.map((action) => ({ role: p.role, action, allowed: visits.map((v) => decide(p, action, v, visits).allowed) })),
  );
}
