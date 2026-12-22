import { randomUUID } from "node:crypto";
import type { DatabaseSync } from "node:sqlite";
import { ACTIONS, execute, mayApprove, type ActionName, type Role } from "./actions.js";
import { checkSql, DRAFT_TABLES } from "./guard.js";
import type { Model } from "./model.js";
import { detect, downstream, type Anomaly, type Impacted } from "./observe.js";
import { cost, span, tokens, type Span } from "./trace.js";
import { SCENARIOS, type Scenario } from "./warehouse.js";

export const TOOLS = ["detect_orders", "detect_customers", "trace_impact"] as const;
type Tool = (typeof TOOLS)[number];
const DEFAULT_PLAN: Tool[] = ["detect_orders", "detect_customers", "trace_impact"];

export type Proposal = { id: string; action: ActionName; why: string; table: string; status: "waiting" | "done" | "rejected"; result?: string; by?: Role; sql?: string };
export type Narrative = { state: "writing" | "ready" | "unavailable"; text: string; tier: string; label: string };
export type Run = {
  id: string;
  kind: "incident" | "pipeline";
  title: string;
  plannedBy: "model" | "rules";
  pending: boolean;
  anomalies: Anomaly[];
  impact: Impacted[];
  proposals: Proposal[];
  narrative: Narrative;
  draft?: { sql: string; rows: number; source: "model" | "template"; rejected?: string };
  trace: Span[];
};

async function ask(run: Run, model: Model, name: string, system: string, prompt: string, max: number) {
  const t = performance.now();
  try {
    const r = await model(system, prompt, max);
    const [i, o] = [tokens(system + prompt), tokens(r.text)];
    run.trace.push({ name, kind: "model", ms: Math.round(performance.now() - t), ok: true, detail: `${r.tier}: ${r.label}`, tokensIn: i, tokensOut: o, costUsd: cost(i, o) });
    return r;
  } catch (e) {
    run.trace.push({ name, kind: "model", ms: Math.round(performance.now() - t), ok: false, detail: (e as Error).message });
    return null;
  }
}

export function parsePlan(text: string): Tool[] | null {
  const found = [...text.matchAll(/"([a-z_]+)"/g)].map((m) => m[1]!).filter((x) => x !== "tools");
  if (!found.length || found.some((x) => !(TOOLS as readonly string[]).includes(x))) return null;
  const plan = [...new Set(found)] as Tool[];
  return plan.some((t) => t.startsWith("detect")) && plan.at(-1) === "trace_impact" ? plan : null;
}

function propose(a: Anomaly): Omit<Proposal, "id" | "status">[] {
  const why = `${a.kind.replace("_", " ")} on ${a.table}: ${a.observed}, expected ${a.expected}`;
  const fix: ActionName = a.kind === "schema_drift" ? "apply_column_mapping" : "reload_batch";
  return [
    { action: "pause_sync", why, table: a.table },
    { action: fix, why, table: a.table },
    { action: "resume_sync", why: "Only after the fix is verified", table: a.table },
  ];
}

export const newRun = (kind: Run["kind"], title: string): Run => ({
  id: randomUUID(),
  kind,
  title,
  plannedBy: "rules",
  pending: true,
  anomalies: [],
  impact: [],
  proposals: [],
  narrative: { state: "writing", text: "", tier: "", label: "" },
  trace: [],
});

/** With no planner model the rule plan runs at once. */
export async function investigate(db: DatabaseSync, scenario: Scenario, planner: Model | null, run = newRun("incident", SCENARIOS[scenario].alert)): Promise<Run> {
  const reply =
    planner &&
    (await ask(
      run,
      planner,
      "plan",
      `You plan a data incident investigation. Tools: ${TOOLS.join(", ")}. Reply with only a JSON array of tool names, checks first and trace_impact last.`,
      `Alert: ${SCENARIOS[scenario].alert}`,
      48,
    ));
  const planned = reply && parsePlan(reply.text);
  // The checks are cheap and safe, so a model plan may reorder them but never skip one.
  const plan = planned && DEFAULT_PLAN.every((t) => planned.includes(t)) ? planned : DEFAULT_PLAN;
  run.plannedBy = planned === plan ? "model" : "rules";
  if (planner) run.trace.push({
    name: "plan check",
    kind: "guard",
    ms: 0,
    ok: run.plannedBy === "model",
    detail: run.plannedBy === "model" ? `model plan accepted: ${plan.join(" > ")}` : `model plan missing or invalid, rule plan used: ${plan.join(" > ")}`,
  });

  for (const tool of plan) {
    if (tool === "trace_impact") {
      const broken = [...new Set(run.anomalies.map((a) => a.table))];
      for (const t of broken) {
        const hit = span(run.trace, `trace_impact(${t})`, "tool", () => downstream(db, t), (v) => v.map((x) => x.name).join(", "));
        run.impact.push(...hit.filter((h) => !run.impact.some((i) => i.name === h.name)));
      }
    } else {
      const table = tool === "detect_orders" ? "raw_orders" : "raw_customers";
      run.anomalies.push(...span(run.trace, `${tool}(${table})`, "tool", () => detect(db, table), (v) => (v.length ? v.map((a) => `${a.kind}: ${a.observed}`).join("; ") : "normal")));
    }
  }
  const seen = new Set<ActionName>();
  for (const p of run.anomalies.flatMap(propose)) {
    if (seen.has(p.action)) continue;
    seen.add(p.action);
    run.proposals.push({ ...p, id: randomUUID(), status: "waiting" });
  }
  run.pending = false;
  return run;
}

export async function narrate(run: Run, model: Model) {
  const facts = run.anomalies.length
    ? `Findings: ${run.anomalies.map((a) => `${a.table} ${a.kind} (${a.observed}, expected ${a.expected})`).join("; ")}. Affected downstream: ${run.impact.map((i) => i.name).join(", ")}.`
    : "Findings: row counts, columns and null rates all match the last 14 days.";
  const r = await ask(run, model, "explain", "You are a data engineer. In at most two short sentences, say what happened and who is affected. Use only the findings.", facts, 90);
  run.narrative = r?.text ? { state: "ready", text: r.text, tier: r.tier, label: r.label } : { state: "unavailable", text: facts, tier: "none", label: "model unavailable, findings shown as computed" };
}

export const TEMPLATES: { match: RegExp; sql: string }[] = [
  { match: /refund|status|daily|per day|by day/i, sql: "SELECT day, status, COUNT(*) AS orders, ROUND(SUM(amount_cents) / 100.0, 2) AS amount FROM raw_orders GROUP BY day, status ORDER BY day" },
  { match: /customer|account|lifetime|value|top/i, sql: "SELECT id, plan, lifetime_value FROM dim_customers ORDER BY lifetime_value DESC LIMIT 20" },
  { match: /./, sql: "SELECT plan, ROUND(SUM(revenue), 2) AS revenue, SUM(orders) AS orders FROM fct_revenue_daily GROUP BY plan ORDER BY revenue DESC" },
];

const SCHEMA = "raw_orders(id, customer_id, day, amount_cents, status); stg_orders(id, customer_id, day, amount); fct_revenue_daily(day, plan, revenue, orders); dim_customers(id, plan, lifetime_value)";

export async function draftPipeline(db: DatabaseSync, request: string, model: Model, run = newRun("pipeline", request)): Promise<Run> {
  const reply = await ask(run, model, "draft_sql", `Write one SQLite SELECT for the request. Tables: ${SCHEMA}. Reply with SQL only, no explanation.`, request, 80);
  const fromModel = /select\b[\s\S]*?(?=```|$)/i.exec(reply?.text ?? "")?.[0]?.trim();
  const checked = fromModel ? checkSql(db, fromModel) : { ok: false as const, reason: "model returned no SQL" };
  run.trace.push({ name: "sql guard (model draft)", kind: "guard", ms: 0, ok: checked.ok, detail: checked.ok ? "single read-only SELECT, in scope, dry run passed" : checked.reason });
  let source: "model" | "template" = "model";
  let final = checked;
  if (!checked.ok) {
    source = "template";
    final = checkSql(db, TEMPLATES.find((t) => t.match.test(request))!.sql);
    run.trace.push({ name: "sql guard (template)", kind: "guard", ms: 0, ok: final.ok, detail: final.ok ? "template passed" : final.reason });
  }
  if (!final.ok) throw new Error(final.reason);
  run.plannedBy = source === "model" ? "model" : "rules";
  run.draft = { sql: final.sql, rows: final.rows, source, rejected: checked.ok ? undefined : checked.reason };
  run.narrative = { state: "ready", text: "", tier: reply?.tier ?? "none", label: reply?.label ?? "model unavailable" };
  const tables = DRAFT_TABLES.filter((t) => new RegExp(`\\b${t}\\b`, "i").test(final.sql));
  run.impact = tables.map((t) => ({ name: t, kind: "table" as const, owner: "data", description: "upstream of the new pipeline", depth: 0 }));
  run.proposals.push({ id: randomUUID(), action: "activate_pipeline", why: `Dry run returned ${final.rows} rows`, table: "agent_pipeline", status: "waiting", sql: final.sql });
  run.pending = false;
  return run;
}

export class Denied extends Error {}

export function decide(db: DatabaseSync, run: Run, proposalId: string, role: Role, approve: boolean): Proposal {
  const p = run.proposals.find((x) => x.id === proposalId);
  if (!p) throw new Denied("unknown proposal");
  if (p.status !== "waiting") throw new Denied("already decided");
  if (!mayApprove(role, p.action)) {
    run.trace.push({ name: `permission(${p.action})`, kind: "guard", ms: 0, ok: false, detail: `${role} may not decide; needs ${ACTIONS[p.action].approver}` });
    throw new Denied(`${p.action} needs the ${ACTIONS[p.action].approver} role`);
  }
  if (approve && p.action === "resume_sync") {
    const stillBroken = [...detect(db, "raw_orders"), ...detect(db, "raw_customers")];
    if (stillBroken.length) {
      run.trace.push({ name: "release gate(resume_sync)", kind: "guard", ms: 0, ok: false, detail: `still failing: ${stillBroken.map((a) => a.kind).join(", ")}` });
      throw new Denied("the data still fails its checks; apply the fix first");
    }
  }
  p.by = role;
  if (!approve) {
    p.status = "rejected";
    run.trace.push({ name: p.action, kind: "action", ms: 0, ok: true, detail: `rejected by ${role}` });
    return p;
  }
  p.result = span(run.trace, p.action, "action", () => execute(db, p.action, p.table, p.sql), (v) => `approved by ${role}: ${v}`);
  p.status = "done";
  if (run.kind === "incident") {
    const left = span(run.trace, "verify", "tool", () => [...detect(db, "raw_orders"), ...detect(db, "raw_customers")], (v) => (v.length ? `${v.length} check(s) still failing` : "all checks pass"));
    run.anomalies = left;
  }
  return p;
}
