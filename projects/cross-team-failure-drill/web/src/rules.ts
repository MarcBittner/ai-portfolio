import type { Call, Design, Service } from "./design";
import { compile, runAll, type Drill, type Model, type Out, type Table } from "./engine";

export type RuleId = "answer" | "promise" | "blip" | "repeat" | "capacity" | "cost" | "normal";
export interface Finding { rule: RuleId; text: string }
export interface DrillResult { drill: Drill; out: Out; findings: Finding[]; cost: number }
export interface Review { model: Model; results: DrillResult[]; tight: { service: Service; call: Call; needs: number }[]; failed: number }

export const RULES: Record<RuleId, string> = {
  answer: "Customer gets an answer",
  promise: "Answer within the promise",
  blip: "One error does not cost the full answer",
  repeat: "Nothing is ordered twice",
  capacity: "Retries stay under the rate limit",
  cost: "Cost per request under the limit",
  normal: "Timeouts leave room for a slow normal day",
};

export const secs = (ms: number) => `${(ms / 1000).toFixed(1)} s`;
export const usd = (n: number) => `$${n.toFixed(2)}`;
const num = (n: number) => String(Math.round(n * 100) / 100);
const EPS = 1e-9;

/** The shortest sound timeout for a normal time: a tenth to spare, in steps of 100 ms. */
export const roomFor = (normal: number) => Math.ceil(Math.round(normal * 1.1) / 100) * 100;

/** A vendor bills each effect once per request key. A dependency without an effect bills every call it did not refuse. */
export function costOf(m: Model, d: Drill, o: Out): number {
  return m.leaves.reduce((sum, l, i) => {
    const refused = l.name !== d.leaf ? 0 : d.mode === "error" ? o.calls[i] : d.mode === "blip" ? 1 : 0;
    const billed = l.effect ? o.same[i] + o.fresh[i] : o.calls[i] - refused;
    return sum + billed * l.cost_usd;
  }, 0);
}

export function findings(m: Model, d: Drill, o: Out, healthy: Out, skip?: RuleId): Finding[] {
  const j = m.design.journey, found: Finding[] = [];
  const add = (rule: RuleId, text: string) => { if (rule !== skip) found.push({ rule, text }); };
  if (o.st === 2) add("answer", `The customer gets an error after ${secs(o.dur)}.`);
  if (d.mode === "blip" && o.st === 1) add("blip", "A single error is enough to lose the full answer.");
  if (o.dur > j.promise_ms) add("promise", `The customer waits ${secs(o.dur)}. The promise is ${secs(j.promise_ms)}.`);
  m.leaves.forEach((l, i) => {
    const times = o.same[i] + o.fresh[i], meant = healthy.same[i] + healthy.fresh[i];
    if (times > meant) add("repeat", `The ${l.effect} happens ${times} times for one request.`);
    const load = o.calls[i] * j.requests_per_s;
    if (load > l.capacity_rps + EPS) add("capacity", `${l.name} gets ${o.calls[i]} calls for one request: ${num(load)} a second against a limit of ${num(l.capacity_rps)}.`);
  });
  const cost = costOf(m, d, o);
  if (cost > j.cost_limit_usd + EPS) add("cost", `One request costs ${usd(cost)}. The limit is ${usd(j.cost_limit_usd)}.`);
  return found;
}

export function review(design: Design): Review {
  const model = compile(design), table: Table = runAll(model);
  const top = table.get(design.journey.entry)!;
  const tight = design.services.flatMap((service) => service.calls
    .map((call) => ({ service, call, needs: table.get(call.to)![0].dur }))
    .filter((x) => x.call.timeout_ms < roomFor(x.needs)));
  const results = model.drills.map((drill, k) => ({ drill, out: top[k], findings: findings(model, drill, top[k], top[0]), cost: costOf(model, drill, top[k]) }));
  for (const t of tight) results[0].findings.push({ rule: "normal", text: `${t.service.name} gives up on ${t.call.to} after ${secs(t.call.timeout_ms)}, but a slow normal answer takes ${secs(t.needs)} and needs ${secs(roomFor(t.needs))} to be safe.` });
  return { model, results, tight, failed: results.filter((r) => r.findings.length).length };
}

export interface OwnCheck { team: string; services: Service[]; calls: { service: Service; call: Call }[]; problems: string[] }

/** What a review of one service at a time can see: its own settings and the published speed of what it calls directly. */
export function ownReviews(d: Design): OwnCheck[] {
  const by = new Map(d.services.map((s) => [s.name, s]));
  return [...new Set(d.services.map((s) => s.team))].map((team) => {
    const services = d.services.filter((s) => s.team === team);
    const calls = services.flatMap((service) => service.calls.map((call) => ({ service, call })));
    const problems = calls.flatMap(({ service, call }) => {
      const to = by.get(call.to)!, name = `${service.name} to ${call.to}`, out: string[] = [];
      if (call.attempts > 3) out.push(`${name}: more than 3 tries`);
      if (call.attempts > 1 && call.backoff_ms === 0) out.push(`${name}: retries without a pause`);
      if (!to.calls.length && call.timeout_ms < roomFor(to.p99_ms)) out.push(`${name}: timeout too close to its p99`);
      return out;
    });
    return { team, services, calls, problems };
  });
}
