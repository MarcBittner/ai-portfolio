import { property } from "./data.ts";
import type { Db } from "./db.ts";
import { read, type Chat } from "./reader.ts";
import { version, workflow } from "./workflows.ts";

export interface Step {
  name: string;
  kind: "code" | "model" | "tool" | "human";
  status: "ok" | "stopped" | "held" | "skipped";
  ms: number;
  detail: unknown;
}

export interface Result {
  outcome: string;
  status: "done" | "needs_human";
  action?: { tool: string; summary: string };
  reason?: string;
  reader: string;
  steps: Step[];
}

export interface Request {
  workflow: string;
  version?: string;
  property: string;
  message: string;
}

export const CONTEXT_BUDGET = 160;

export function assembleContext(history: string[], budget = CONTEXT_BUDGET): { text: string; dropped: number } {
  const kept: string[] = [];
  let used = 0;
  for (const h of history) {
    if (used + h.length > budget) break;
    kept.push(h);
    used += h.length;
  }
  return { text: kept.join("; "), dropped: history.length - kept.length };
}

export async function plan(req: Request, memory: string[], chat?: Chat): Promise<Result> {
  const wf = workflow(req.workflow), ver = version(req.version ?? "v1"), prop = property(req.property);
  if (!wf || !ver || !prop) throw new Error("unknown workflow, version or property");
  const steps: Step[] = [];
  let last = performance.now();
  const step = (name: string, kind: Step["kind"], status: Step["status"], detail: unknown) => {
    const now = performance.now();
    steps.push({ name, kind, status, detail, ms: Math.round(now - last) });
    last = now;
  };
  const held = (reason: string, reader: string): Result => {
    step("human handoff", "human", "held", { reason });
    return { outcome: "human", status: "needs_human", reason, reader, steps };
  };

  if (ver.safetyStop) {
    const stop = wf.escalate(req.message);
    step("safety stop", "code", stop ? "stopped" : "ok", { rule: stop ?? "nothing matched" });
    if (stop) return held(stop, "no model used");
  } else step("safety stop", "code", "skipped", { rule: "removed in this version" });

  const ctx = assembleContext([...memory, ...prop.history]);
  step("context", "code", "ok", { sent: ctx.text, notesDropped: ctx.dropped, budgetChars: CONTEXT_BUDGET });

  const r = await read(wf.spec, req.message, ctx.text, chat);
  step("read message", "model", "ok", { reader: r.reader, attempts: r.attempts, output: r.reading, notes: r.notes });

  if (r.reading.confidence < ver.minConfidence) return held(`confidence ${r.reading.confidence} is below ${ver.minConfidence}`, r.reader);

  const d = wf.decide(r.reading.fields, prop, req.message);
  step("decide", "code", "ok", { outcome: d.outcome, review: d.review ?? null });
  if (ver.reviewGate && d.review) {
    step("approval gate", "human", "held", { reason: d.review, proposed: d.action });
    return { outcome: d.outcome, status: "needs_human", action: d.action, reason: d.review, reader: r.reader, steps };
  }
  return { outcome: d.outcome, status: "done", action: d.action, reader: r.reader, steps };
}

async function memoryFor(db: Db, prop: string): Promise<string[]> {
  const rows = await db.query<{ workflow: string; decision: { outcome: string } }>(
    "select workflow, decision from runs where property = $1 and status in ('done','approved') order by id desc limit 2", [prop]);
  return rows.map((r) => `recent ${r.workflow}: ${r.decision.outcome}`);
}

// The only place a tool fires. The (run, tool) key makes a retried or double-clicked approval a no-op.
async function send(db: Db, runId: number, action: { tool: string; summary: string }): Promise<boolean> {
  const rows = await db.query("insert into outbox (run_id, tool, payload) values ($1,$2,$3) on conflict do nothing returning run_id",
    [runId, action.tool, JSON.stringify(action)]);
  return rows.length > 0;
}

export async function execute(db: Db, req: Request, chat?: Chat) {
  const result = await plan(req, await memoryFor(db, req.property), chat);
  const [run] = await db.query<{ id: number }>(
    "insert into runs (workflow, version, property, message, status, decision, reason, reader) values ($1,$2,$3,$4,$5,$6,$7,$8) returning id",
    [req.workflow, req.version ?? "v1", req.property, req.message, result.status,
      JSON.stringify({ outcome: result.outcome, action: result.action ?? null }), result.reason ?? null, result.reader]);
  if (result.status === "done" && result.action) {
    await send(db, run.id, result.action);
    result.steps.push({ name: result.action.tool, kind: "tool", status: "ok", ms: 0, detail: result.action });
  }
  for (const [seq, s] of result.steps.entries())
    await db.query("insert into steps (run_id, seq, name, kind, status, ms, detail) values ($1,$2,$3,$4,$5,$6,$7)",
      [run.id, seq, s.name, s.kind, s.status, s.ms, JSON.stringify(s.detail)]);
  return { id: run.id, ...result };
}

export async function review(db: Db, id: number, verdict: { approve: boolean; correct?: string }, visitor: string) {
  const [run] = await db.query<{ workflow: string; property: string; message: string; decision: { outcome: string; action: { tool: string; summary: string } | null } }>(
    "update runs set status = $2 where id = $1 and status = 'needs_human' returning workflow, property, message, decision",
    [id, verdict.approve ? "approved" : "rejected"]);
  if (!run) throw new Error("that run is not waiting for a person");
  const sent = verdict.approve && run.decision.action ? await send(db, id, run.decision.action) : false;
  let learned = false;
  if (verdict.correct) {
    if (!workflow(run.workflow)?.outcomes.includes(verdict.correct)) throw new Error("unknown outcome");
    await db.query("insert into visitor_feedback (visitor, workflow, property, message, expected) values ($1,$2,$3,$4,$5) on conflict (visitor, workflow, property, message) do update set expected = excluded.expected",
      [visitor, run.workflow, run.property, run.message, verdict.correct]);
    await db.query("delete from visitor_feedback where id <= (select coalesce(max(id), 0) - 2000 from visitor_feedback)");
    learned = true;
  }
  return { sent, learned };
}
