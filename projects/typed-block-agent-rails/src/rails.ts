import { BLOCKS, STARTER, isBlockType, type Block, type BlockType, type Space } from "./blocks.js";
import type { Issue } from "./check.js";

export const TODAY = "2026-12-01";
export const MAX_BLOCKS = 12;

export type Op =
  | { op: "add"; id: string; type: BlockType; props: Record<string, unknown> }
  | { op: "update"; id: string; props: Record<string, unknown> }
  | { op: "remove"; id: string };

export type Scope = { allowedTypes: BlockType[]; maxOps: number };
export type Gate = "shape" | "block-schema" | "scope" | "invariants";
export type Verdict =
  | { accepted: true; space: Space; diff: string[] }
  | { accepted: false; gate: Gate; issues: Issue[] };

const reject = (gate: Gate, issues: Issue[]): Verdict => ({ accepted: false, gate, issues });
const clone = (s: Space): Space => structuredClone(s);

function parseOps(raw: unknown): Op[] | Issue[] {
  if (!Array.isArray(raw) || raw.length === 0) return [{ path: "ops", code: "type", message: "ops must be a non-empty list" }];
  const issues: Issue[] = [];
  const ops: Op[] = [];
  raw.forEach((o, i) => {
    const p = `ops[${i}]`;
    const r = (o ?? {}) as Record<string, unknown>;
    if (typeof r.id !== "string" || !r.id) return void issues.push({ path: `${p}.id`, code: "type", message: "id is required" });
    if (r.op === "remove") return void ops.push({ op: "remove", id: r.id });
    if (typeof r.props !== "object" || r.props === null || Array.isArray(r.props))
      return void issues.push({ path: `${p}.props`, code: "type", message: "props must be an object" });
    if (r.op === "update") return void ops.push({ op: "update", id: r.id, props: r.props as Record<string, unknown> });
    if (r.op === "add") {
      if (!isBlockType(r.type)) return void issues.push({ path: `${p}.type`, code: "unknown_block", message: `no block type "${String(r.type)}"` });
      return void ops.push({ op: "add", id: r.id, type: r.type, props: r.props as Record<string, unknown> });
    }
    issues.push({ path: `${p}.op`, code: "enum", message: "op must be add, update or remove" });
  });
  return issues.length ? issues : ops;
}

function apply(space: Space, ops: Op[]): { space: Space; issues: Issue[] } {
  const next = clone(space);
  const issues: Issue[] = [];
  ops.forEach((o, i) => {
    const at = next.blocks.findIndex((b) => b.id === o.id);
    const p = `ops[${i}].id`;
    if (o.op === "add") {
      if (at >= 0) issues.push({ path: p, code: "duplicate_id", message: `${o.id} already exists` });
      else next.blocks.push({ id: o.id, type: o.type, props: o.props });
    } else if (at < 0) issues.push({ path: p, code: "missing_block", message: `${o.id} does not exist` });
    else if (o.op === "remove") next.blocks.splice(at, 1);
    else next.blocks[at] = { ...next.blocks[at], props: { ...next.blocks[at].props, ...o.props } };
  });
  return { space: next, issues };
}

function schemaIssues(blocks: Block[]): Issue[] {
  return blocks.flatMap((b) => {
    const r = BLOCKS[b.type](b.props, b.id);
    return r.ok ? [] : r.issues;
  });
}

function invariantIssues(s: Space): Issue[] {
  const out: Issue[] = [];
  const has = (t: BlockType) => s.blocks.some((b) => b.type === t);
  if (s.blocks.length > MAX_BLOCKS) out.push({ path: "space", code: "too_many_blocks", message: `a space holds at most ${MAX_BLOCKS} blocks` });
  for (const b of s.blocks) {
    if (b.type === "course" && Number(b.props.priceCents) > 0 && !has("payment"))
      out.push({ path: b.id, code: "paid_without_payment", message: "a paid course needs a payment block in the same space" });
    if (b.type === "event" && String(b.props.date) < TODAY)
      out.push({ path: b.id, code: "event_in_past", message: `event date is before ${TODAY}` });
    if (b.type === "discussion" && b.props.moderated === false && has("payment") && b.props.category === "help")
      out.push({ path: b.id, code: "unmoderated_support", message: "a help forum in a paid space must stay moderated" });
  }
  return out;
}

export function review(space: Space, scope: Scope, rawOps: unknown): Verdict {
  const parsed = parseOps(rawOps);
  if (parsed.length && !("op" in (parsed[0] as object))) return reject("shape", parsed as Issue[]);
  const ops = parsed as Op[];
  const applied = apply(space, ops);
  if (applied.issues.length) return reject("shape", applied.issues);
  const touched = new Set(ops.map((o) => o.id));
  const touchedBlocks = [...space.blocks, ...applied.space.blocks].filter((b) => touched.has(b.id));
  const scopeIssues: Issue[] = [];
  if (ops.length > scope.maxOps) scopeIssues.push({ path: "ops", code: "too_many_ops", message: `this task allows ${scope.maxOps} operation(s)` });
  for (const b of touchedBlocks)
    if (!scope.allowedTypes.includes(b.type)) scopeIssues.push({ path: b.id, code: "out_of_scope", message: `this task may not touch ${b.type} blocks` });
  if (scopeIssues.length) return reject("scope", dedupe(scopeIssues));
  const schema = schemaIssues(applied.space.blocks.filter((b) => touched.has(b.id)));
  if (schema.length) return reject("block-schema", schema);
  const inv = invariantIssues(applied.space);
  if (inv.length) return reject("invariants", inv);
  return { accepted: true, space: applied.space, diff: ops.map(describe) };
}

const dedupe = (xs: Issue[]) => xs.filter((x, i) => xs.findIndex((y) => y.path === x.path && y.code === x.code) === i);
export const describe = (o: Op) => (o.op === "remove" ? `- ${o.id}` : o.op === "add" ? `+ ${o.id} (${o.type}) ${JSON.stringify(o.props)}` : `~ ${o.id} ${JSON.stringify(o.props)}`);
export const starter = () => clone(STARTER);
