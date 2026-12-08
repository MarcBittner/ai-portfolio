import { clampPlan, evaluate, Plan, Spike, tune, Verdict } from "./capacity";
import { applyFixes, FIXES, FIX_IDS } from "./fixes";
import { Ask } from "./llm";
import { Policy } from "./rules";
import { failing, runSuite, TestResult } from "./suite";

export interface Source { by: "model" | "code"; tier?: string; label?: string; note?: string }

export interface RulesProposal {
  source: Source;
  chosen: string[];
  invented: string[];
  trap: string[];
  useless: string[];
  missed: string[];
  before: TestResult[];
  after: TestResult[];
  pass: boolean;
  policy: Policy;
}

export function plannedFixes(results: TestResult[]): string[] {
  return [...new Set(failing(results).map((t) => t.fix).filter((f): f is string => Boolean(f)))];
}

export function gradeFixes(policy: Policy, ids: string[], source: Source): RulesProposal {
  const before = runSuite(policy);
  const known = ids.filter((i) => FIX_IDS.includes(i));
  const invented = ids.filter((i) => !FIX_IDS.includes(i));
  const trap = known.filter((i) => FIXES.find((f) => f.id === i)?.trap);
  const next = applyFixes(policy, known);
  const after = runSuite(next);
  const needed = plannedFixes(before);
  const useless = known.filter((i) => !needed.includes(i) && !trap.includes(i));
  const missed = needed.filter((i) => !known.includes(i));
  return { source, chosen: known, invented, trap, useless, missed, before, after, pass: failing(after).length === 0, policy: next };
}

export const RULES_MAX_TOKENS = 60;
export const CAP_MAX_TOKENS = 60;
export const RULES_SYSTEM = 'You repair Firestore-style security rules. Reply with JSON only: {"fixes":["fix.id", ...]}. Use only ids from the catalog. Choose the fewest fixes that cover every failing test.';

export function rulesPrompt(results: TestResult[]): string {
  const fails = failing(results).map((t) => `${t.id} ${t.title}: ${t.detail}`).join("\n");
  const cat = FIXES.map((f) => `${f.id}: ${f.text}`).join("\n");
  return `Failing tests:\n${fails}\n\nCatalog:\n${cat}`;
}

export function parseFixIds(text: string): string[] {
  const found = text.match(/[a-z]+\.[a-z_]+/g) ?? [];
  return [...new Set(found)];
}

export async function proposeRules(policy: Policy, ask: Ask | undefined, skipped = false): Promise<RulesProposal> {
  const base = runSuite(policy);
  if (failing(base).length === 0) return gradeFixes(policy, [], { by: "code", note: "nothing failing" });
  if (!ask) return gradeFixes(policy, plannedFixes(base), { by: "code", note: skipped ? "you chose the code planner" : "no model configured: the code planner answered" });
  try {
    const a = await ask(RULES_SYSTEM, rulesPrompt(base), RULES_MAX_TOKENS);
    return gradeFixes(policy, parseFixIds(a.text), { by: "model", tier: a.tier, label: a.label });
  } catch (e) {
    return gradeFixes(policy, plannedFixes(base), { by: "code", note: `model unavailable (${e instanceof Error ? e.message : String(e)}): the code planner answered` });
  }
}

export interface CapacityProposal {
  source: Source;
  plan: Plan;
  problems: string[];
  verdict: Verdict;
  naive: Verdict;
  tuned: { plan: Plan; verdict: Verdict } | null;
}

export const CAP_SYSTEM = 'You size a launch for an artist drop. Reply with JSON only: {"cache_ttl_s":0-60,"shards":1-64,"queue":true|false}. cache_ttl_s is the edge cache time of the drop page; shards is the number of counter documents; queue buffers pre-save writes.';

export function capPrompt(s: Spike, naive: Verdict): string {
  return `${s.title}: ${s.fans} fans in ${s.windowS}s, burst x3. Pre-save writes arrive at ${naive.presaveRps.toFixed(0)}/s, page loads at ${naive.peakPageRps.toFixed(0)}/s. Origin handles 400 req/s. A counter document takes 1 write/s; with queue each takes 100/s but adds a 5 s delay. Cheaper is better.`;
}

export function parsePlan(text: string): { cacheTtlS?: unknown; shards?: unknown; queue?: unknown } {
  const m = text.match(/\{[^{}]*\}/);
  if (!m) throw new Error("no JSON in the answer");
  const j = JSON.parse(m[0]) as Record<string, unknown>;
  return { cacheTtlS: j.cache_ttl_s, shards: j.shards, queue: j.queue };
}

export async function proposeCapacity(s: Spike, ask: Ask | undefined, skipped = false): Promise<CapacityProposal> {
  const naive = evaluate(s, { cacheTtlS: 0, shards: 1, queue: false });
  const tuned = tune(s);
  const finish = (source: Source, raw: Parameters<typeof clampPlan>[0]): CapacityProposal => {
    const { plan, problems } = clampPlan(raw);
    return { source, plan, problems, verdict: evaluate(s, plan), naive, tuned };
  };
  const fallback = (note: string) => finish({ by: "code", note }, tuned ? { cacheTtlS: tuned.plan.cacheTtlS, shards: tuned.plan.shards, queue: tuned.plan.queue } : {});
  if (!ask) return fallback(skipped ? "you chose the code tuner" : "no model configured: the code tuner answered");
  try {
    const a = await ask(CAP_SYSTEM, capPrompt(s, naive), CAP_MAX_TOKENS);
    return finish({ by: "model", tier: a.tier, label: a.label }, parsePlan(a.text));
  } catch (e) {
    return fallback(`model unavailable (${e instanceof Error ? e.message : String(e)}): the code tuner answered`);
  }
}
