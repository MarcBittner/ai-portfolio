import { stringify } from "yaml";
import type { Change } from "./diff.js";
import { runGate, type GateResult } from "./gate.js";
import type { Chat } from "./llm.js";
import { parseDoc } from "./spec.js";

export type Strategy = "restore" | "optional" | "deprecate";
export const STRATEGIES: Record<Strategy, string> = {
  restore: "put the old definition back",
  optional: "accept the new input but do not require it",
  deprecate: "keep the old thing next to the new one, marked deprecated with a sunset date",
};

export function allowed(c: Change): Strategy[] {
  if (["required-added", "became-required", "param-required", "param-added-required"].includes(c.kind)) return ["optional"];
  if (["field-removed", "op-removed", "param-removed"].includes(c.kind) && c.field !== "") return ["deprecate", "restore"];
  if (c.kind === "op-removed") return ["deprecate", "restore"];
  return ["restore"];
}

export type Step = { change: string; message: string; strategy: Strategy; chosenBy: "model" | "rule" | "only option" };

// Walks a field path through a raw document, following $ref so edits land in the shared schema.
function node(doc: any, start: any, path: string[]): any {
  const deref = (n: any) => (n?.$ref ? doc.components?.schemas?.[String(n.$ref).split("/").pop()!] : n);
  let n = deref(start);
  for (const part of path) {
    n = deref(n?.properties?.[part.replace("[]", "")]);
    if (part.endsWith("[]")) n = deref(n?.items);
  }
  return n;
}

function operation(doc: any, id: string): { path: string; method: string; op: any } | undefined {
  for (const [path, item] of Object.entries<any>(doc.paths))
    for (const [method, op] of Object.entries<any>(item)) if (op?.operationId === id) return { path, method, op };
}

export function sunsetDate(from = new Date()): string {
  // First of the month at least 90 days out, so identical requests stay cacheable from day to day.
  const d = new Date(from.getTime() + 90 * 86_400_000);
  return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1)).toISOString().slice(0, 10);
}

export function applyStep(base: any, head: any, c: Change, strategy: Strategy): void {
  const was = operation(base, c.op)!;
  if (c.kind === "op-removed") {
    const op = structuredClone(was.op);
    if (strategy === "deprecate") Object.assign(op, { deprecated: true, "x-sunset": sunsetDate() });
    (head.paths[was.path] ??= {})[was.method] = op;
    return;
  }
  const item = head.paths[was.path];
  const now = item?.[was.method];
  if (!now) return;
  if (c.kind === "op-renamed") now.operationId = c.op;
  else if (c.kind === "scope-changed") now["x-scope"] = was.op["x-scope"];
  else if (c.side === "param") {
    const old = (was.op.parameters ?? []).find((p: any) => p.name === c.field);
    now.parameters ??= [];
    const i = now.parameters.findIndex((p: any) => p.name === c.field);
    if (strategy === "optional") now.parameters[i].required = false;
    else if (i < 0) now.parameters.push(structuredClone(old));
    else now.parameters[i] = structuredClone(old);
  } else {
    const code = was.op.responses?.["200"] ? "200" : "201";
    const pick = (op: any) => (c.side === "request" ? op.requestBody : op.responses?.[code] ?? op.responses?.["200"])?.content?.["application/json"]?.schema;
    if (c.field === "") {
      if (c.side === "request") now.requestBody = structuredClone(was.op.requestBody);
      else (now.responses ??= {})[code] = structuredClone(was.op.responses[code]);
      return;
    }
    const path = c.field.split(".");
    let leaf = path.pop()!;
    const items = leaf.endsWith("[]");
    leaf = leaf.replace("[]", "");
    const oldParent = node(base, pick(was.op), path);
    const newParent = node(head, pick(now), path);
    if (!oldParent || !newParent) return;
    if (strategy === "optional") {
      newParent.required = (newParent.required ?? []).filter((r: string) => r !== leaf);
      return;
    }
    const old = structuredClone(oldParent.properties[leaf]);
    if (strategy === "deprecate") Object.assign(items ? old.items : old, { deprecated: true, "x-sunset": sunsetDate() });
    (newParent.properties ??= {})[leaf] = old;
    if (oldParent.required?.includes(leaf)) newParent.required = [...new Set([...(newParent.required ?? []), leaf])];
  }
}

export function parseChoices(text: string, changes: Change[]): Map<string, Strategy> {
  const out = new Map<string, Strategy>();
  for (const m of text.matchAll(/\b(c\d+)\b[^a-z\n]*(restore|optional|deprecate)\b/gi)) {
    const change = changes.find((c) => c.id === m[1].toLowerCase());
    const s = m[2].toLowerCase() as Strategy;
    if (change && allowed(change).includes(s) && !out.has(change.id)) out.set(change.id, s);
  }
  return out;
}

export async function repair(baseText: string, headText: string, chat: Chat, visitor = "") {
  const before = runGate(baseText, headText);
  const targets = before.changes.filter((c) => c.severity === "breaking").slice(0, 12);
  if (!targets.length) return { steps: [] as Step[], spec: headText, before, after: before, model: null };
  const open = targets.filter((c) => allowed(c).length > 1);
  const reply = open.length
    ? await chat(
        "You choose how to keep old API clients working. Reply with one line per id, nothing else: the id, a colon, one word (deprecate or restore). Choose deprecate when something was replaced or retired. Example:\nc7: deprecate",
        `${open.map((c) => `${c.id}: ${c.message}`).join("\n")}\n\nReply for ${open.map((c) => c.id).join(", ")}. One word each.`,
        visitor,
        Math.min(8 * open.length + 12, 60),
      )
    : null;
  const picked = parseChoices(reply?.text ?? "", open);
  const base = parseDoc(baseText);
  const head = parseDoc(headText);
  const steps: Step[] = targets.map((c) => {
    const strategy = picked.get(c.id) ?? allowed(c)[0];
    applyStep(base, head, c, strategy);
    return { change: c.id, message: c.message, strategy, chosenBy: allowed(c).length === 1 ? "only option" : picked.has(c.id) ? "model" : "rule" };
  });
  const spec = stringify(head, { aliasDuplicateObjects: false });
  const after: GateResult = runGate(baseText, spec);
  return { steps, spec, before, after, model: reply && { tier: reply.tier, label: reply.label } };
}

export function templateNotice(r: GateResult): string {
  const teams = r.brokenTeams.length ? r.brokenTeams.join(", ") : "all API consumers";
  const items = r.changes.filter((c) => c.severity === "breaking").slice(0, 5).map((c) => `- ${c.message}`);
  return `To: ${teams}\nA proposed API change would break existing callers:\n${items.join("\n")}\nPlan: add the new shape beside the old one, move callers, remove the old shape after ${sunsetDate()}.`;
}

// A notice naming a team that is not affected sends the wrong people to work, so it is rejected.
export function noticeProblem(text: string, r: GateResult, allTeams: string[]): string | null {
  const lower = text.toLowerCase();
  if (text.trim().length < 40) return "too short";
  const wrong = allTeams.find((t) => !r.brokenTeams.includes(t) && lower.includes(t));
  if (wrong) return `names ${wrong}, which is not affected`;
  const missed = r.brokenTeams.find((t) => !lower.includes(t));
  if (missed) return `leaves out ${missed}`;
  const dates: string[] = text.match(/\d{4}-\d{2}-\d{2}/g) ?? [];
  const written = text.match(/\b(January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2},? \d{4}/g) ?? [];
  dates.push(...written.map((d) => new Date(`${d.replace(",", "")} UTC`).toISOString().slice(0, 10)));
  if (dates.some((d) => d !== sunsetDate())) return "states a date the plan does not have";
  return null;
}

export async function notice(r: GateResult, allTeams: string[], chat: Chat, visitor = "") {
  const reply = await chat(
    "Write a short migration notice, under 70 words, from a platform team to the listed teams. Name every listed team. Use only the facts given. No greeting fluff.",
    `Teams: ${r.brokenTeams.join(", ") || "all API consumers"}\nRemoval date for the old shape: ${sunsetDate()}\nChanges:\n${r.changes.filter((c) => c.severity === "breaking").slice(0, 5).map((c) => c.message).join("\n")}`,
    visitor,
    130,
  );
  const problem = reply.text ? noticeProblem(reply.text, r, allTeams) : "no model answer";
  return {
    text: problem ? templateNotice(r) : reply.text.trim(),
    source: problem ? ("template" as const) : ("model" as const),
    rejected: reply.text && problem ? problem : null,
    model: { tier: reply.tier, label: reply.label },
  };
}
