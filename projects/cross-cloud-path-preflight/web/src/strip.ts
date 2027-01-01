import type { Reads } from "./types";

type Json = null | boolean | number | string | Json[] | { [k: string]: Json };

const isObject = (v: unknown): v is { [k: string]: Json } => typeof v === "object" && v !== null && !Array.isArray(v);

/** Keeps only the attributes the check reads, so that keys, passwords and user data never leave the browser. */
export function stripPlan(doc: unknown, reads: Reads): { plan: { [k: string]: Json }; kept: number; seen: number } {
  if (!isObject(doc) || !Array.isArray(doc.resource_changes)) {
    throw new Error("This file is not a Terraform plan in JSON. Make it with the two commands above.");
  }
  const types = new Set(reads.types);
  const keys = new Set(reads.keys);
  const notFollowed = new RegExp(reads.not_followed);

  const keep = (v: Json): Json => {
    if (Array.isArray(v)) return v.map(keep);
    if (!isObject(v)) return v;
    return Object.fromEntries(Object.entries(v).filter(([k]) => keys.has(k)).map(([k, x]) => [k, keep(x)]));
  };
  // Of the code only the references between resources are needed, never a constant written in it.
  const refs = (v: Json): Json => {
    if (Array.isArray(v)) return v.map(refs);
    if (!isObject(v)) return null;
    if (Array.isArray(v.references)) return { references: v.references };
    return Object.fromEntries(Object.entries(v).filter(([k]) => keys.has(k)).map(([k, x]) => [k, refs(x)]));
  };
  const inputs = (v: Json): Json => {
    if (!isObject(v)) return {};
    return Object.fromEntries(Object.entries(v).filter(([, x]) => isObject(x) && Array.isArray(x.references)).map(([k, x]) => [k, refs(x)]));
  };
  const module = (m: Json): Json => {
    if (!isObject(m)) return {};
    const resources = (Array.isArray(m.resources) ? m.resources : [])
      .filter((r) => isObject(r) && types.has(String(r.type)))
      .map((r) => (isObject(r) ? { type: r.type, name: r.name, expressions: refs(r.expressions ?? {}) } : r));
    const calls = isObject(m.module_calls) ? m.module_calls : {};
    const outputs = isObject(m.outputs) ? m.outputs : {};
    return {
      resources,
      module_calls: Object.fromEntries(Object.entries(calls).map(([k, c]) => [k, isObject(c) ? { expressions: inputs(c.expressions ?? {}), module: module(c.module ?? {}) } : null])),
      outputs: Object.fromEntries(Object.entries(outputs).map(([k, o]) => [k, isObject(o) ? { expression: refs(o.expression ?? {}) } : null])),
    };
  };

  const all = doc.resource_changes;
  const rows: Json[] = [];
  let kept = 0;
  for (const rc of all) {
    if (!isObject(rc) || !isObject(rc.change)) continue;
    const head: { [k: string]: Json } = {};
    for (const k of ["address", "mode", "type", "name", "index", "module_address"]) if (rc[k] !== undefined) head[k] = rc[k];
    const c = rc.change;
    if (types.has(String(rc.type))) {
      kept++;
      rows.push({ ...head, change: { actions: c.actions ?? [], before: keep(c.before ?? null), after: keep(c.after ?? null), after_unknown: keep(c.after_unknown ?? {}) } });
    } else if (notFollowed.test(String(rc.type)) || (Array.isArray(c.actions) && c.actions[0] !== "no-op")) {
      rows.push({ ...head, change: { actions: c.actions ?? [] } });
    }
  }
  const root = isObject(doc.configuration) ? doc.configuration.root_module : {};
  return {
    plan: { terraform_version: doc.terraform_version ?? "", resource_changes: rows, configuration: { root_module: module(root ?? {}) } },
    kept,
    seen: all.length,
  };
}
