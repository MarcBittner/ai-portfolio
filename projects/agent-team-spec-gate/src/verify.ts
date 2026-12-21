import type { Check, Criterion, Field, Ticket } from "./ticket.js";
import type { Handler, Reply } from "./handlers.js";

export type CheckResult = { check: string; ok: boolean; detail: string };
export type CriterionResult = { id: string; text: string; pass: boolean; results: CheckResult[]; exchange: { request: Record<string, unknown>; status: number; body: Record<string, unknown> } };

function typeOk(v: unknown, f: Field): boolean {
  return f.type === "integer" ? Number.isInteger(v) : typeof v === f.type;
}

export function shapeProblems(ticket: Ticket, reply: Reply): string[] {
  const out: string[] = [];
  if (reply.status >= 400 || reply.body.error !== undefined) {
    if (!ticket.contract.errors.includes(reply.status)) out.push(`status ${reply.status} is not a declared error status (${ticket.contract.errors.join(", ")})`);
    return out;
  }
  const declared = new Set(ticket.contract.response.map((f) => f.name));
  for (const f of ticket.contract.response) {
    const v = reply.body[f.name];
    if (v === undefined) out.push(`missing response field ${f.name}`);
    else if (!typeOk(v, f)) out.push(`field ${f.name} is ${JSON.stringify(v)}, contract says ${f.type}`);
  }
  for (const k of Object.keys(reply.body)) if (!declared.has(k)) out.push(`undeclared field ${k} in the response`);
  return out;
}

function evalCheck(ch: Check, reply: Reply, first: Reply | undefined): CheckResult {
  if (ch.kind === "status") return { check: `status = ${ch.equals}`, ok: reply.status === ch.equals, detail: `got ${reply.status}` };
  const got = reply.body[ch.path];
  const label = `${ch.path} ${ch.op}${ch.value !== undefined ? " " + ch.value : ""}`;
  let ok = false;
  if (ch.op === "present") ok = got !== undefined;
  else if (ch.op === "eq") ok = got === ch.value;
  else if (ch.op === "gte") ok = typeof got === "number" && got >= Number(ch.value);
  else if (ch.op === "lte") ok = typeof got === "number" && got <= Number(ch.value);
  else if (ch.op === "same-as-first") ok = first !== undefined && got === first.body[ch.path];
  const extra = ch.op === "same-as-first" ? ` (first call: ${JSON.stringify(first?.body[ch.path])})` : "";
  return { check: label, ok, detail: `got ${JSON.stringify(got)}${extra}` };
}

export function runCriterion(ticket: Ticket, k: Criterion, handler: Handler): CriterionResult {
  const first = k.repeat ? handler(k.request) : undefined;
  const reply = handler(k.request);
  const results = k.checks.map((ch) => evalCheck(ch, reply, first));
  for (const p of shapeProblems(ticket, reply)) results.push({ check: "contract shape", ok: false, detail: p });
  return { id: k.id, text: k.text, pass: results.every((r) => r.ok), results, exchange: { request: k.request, status: reply.status, body: reply.body } };
}

export function verifyAll(ticket: Ticket, ids: string[], handler: Handler): CriterionResult[] {
  return ticket.criteria.filter((k) => ids.includes(k.id)).map((k) => runCriterion(ticket, k, handler));
}
