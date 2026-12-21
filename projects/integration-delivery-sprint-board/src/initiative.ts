export interface Team { id: string; owner?: string | null; }
export interface Dep { from: string; to: string; contract?: boolean | null; blockedDays?: number | null; }
export interface Initiative { name: string; teams: Team[]; deps: Dep[]; }
export type Verdict = "needs-info" | "block" | "review" | "pass";
export interface Finding { rule: string; verdict: Verdict; detail: string; fix: string; }

export const MAX_BLOCKED_DAYS = 3;
const RANK: Record<Verdict, number> = { pass: 0, review: 1, block: 2, "needs-info": 3 };

export function findCycle(deps: Dep[]): string[] | null {
  const next = new Map<string, string[]>();
  for (const d of deps) next.set(d.from, [...(next.get(d.from) ?? []), d.to]);
  const state = new Map<string, 1 | 2>();
  const path: string[] = [];
  const visit = (n: string): string[] | null => {
    if (state.get(n) === 2) return null;
    if (state.get(n) === 1) return [...path.slice(path.indexOf(n)), n];
    state.set(n, 1);
    path.push(n);
    for (const m of next.get(n) ?? []) {
      const c = visit(m);
      if (c) return c;
    }
    path.pop();
    state.set(n, 2);
    return null;
  };
  for (const n of next.keys()) {
    const c = visit(n);
    if (c) return c;
  }
  return null;
}

export function checkInitiative(i: Initiative): { verdict: Verdict; findings: Finding[] } {
  const findings: Finding[] = [];
  const add = (rule: string, verdict: Verdict, detail: string, fix: string) => findings.push({ rule, verdict, detail, fix });
  for (const t of i.teams) {
    if (t.owner === undefined) add("named-owner", "needs-info", `${t.id}: owner not recorded`, `Ask who owns ${t.id}'s part and record it.`);
    else if (!t.owner) add("named-owner", "block", `${t.id} has no named owner`, `Name one person on ${t.id} accountable for delivery.`);
  }
  for (const d of i.deps) {
    const edge = `${d.from} depends on ${d.to}`;
    if (d.contract === undefined || d.contract === null) add("agreed-contract", "needs-info", `${edge}: contract status unknown`, `Confirm whether ${d.to} has published the interface.`);
    else if (!d.contract) add("agreed-contract", "block", `${edge} with no agreed interface contract`, `Write the request/response contract with ${d.to} before ${d.from} builds against it.`);
    if (typeof d.blockedDays === "number" && d.blockedDays > MAX_BLOCKED_DAYS) add("escalate-blocked", "review", `${edge} has been blocked ${d.blockedDays} days (limit ${MAX_BLOCKED_DAYS})`, `Escalate to both team leads and agree a date in the next stand-up.`);
  }
  const known = new Set(i.teams.map((t) => t.id));
  for (const d of i.deps) for (const n of [d.from, d.to]) if (!known.has(n)) add("known-team", "block", `${n} appears in a dependency but is not in the initiative`, `Add ${n} with an owner or remove the dependency.`);
  const cycle = findCycle(i.deps);
  if (cycle) add("no-cycle", "block", `Circular dependency: ${cycle.join(" -> ")}`, "Break the loop: split the shared piece into its own deliverable that both sides consume.");
  const verdict = findings.reduce<Verdict>((v, f) => (RANK[f.verdict] > RANK[v] ? f.verdict : v), "pass");
  return { verdict, findings };
}

export function sampleInitiative(): Initiative {
  return {
    name: "Consent signal on every ad request",
    teams: [
      { id: "ads-platform", owner: "Priya" },
      { id: "publisher-web", owner: "Marcus" },
      { id: "data-pipeline", owner: "Lena" },
      { id: "identity", owner: "Tomas" },
    ],
    deps: [
      { from: "publisher-web", to: "identity", contract: true, blockedDays: 0 },
      { from: "ads-platform", to: "publisher-web", contract: true, blockedDays: 1 },
      { from: "data-pipeline", to: "ads-platform", contract: true, blockedDays: 0 },
    ],
  };
}
