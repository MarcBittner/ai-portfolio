import type { Finding, Json } from "./types.ts";

const METHODS = ["get", "post", "put", "patch", "delete"];

export function operations(spec: Json): Map<string, Json> {
  const out = new Map<string, Json>();
  for (const [path, item] of Object.entries<Json>(spec?.paths ?? {}))
    for (const m of METHODS) if (item?.[m]) out.set(`${m.toUpperCase()} ${path}`, item[m]);
  return out;
}

function resolve(spec: Json, node: Json | undefined, depth = 0): Json {
  if (!node || depth > 8) return {};
  if (typeof node.$ref === "string") {
    const target = node.$ref.replace(/^#\//, "").split("/").reduce((o: any, k: string) => o?.[k], spec);
    return resolve(spec, target, depth + 1);
  }
  return node;
}

type Fields = Map<string, { type: string; enum?: string[]; required: boolean }>;

function fields(spec: Json, schema: Json | undefined, prefix = "", out: Fields = new Map(), depth = 0): Fields {
  const s = resolve(spec, schema);
  if (depth > 5) return out;
  if (s.type === "array") return fields(spec, s.items, `${prefix}[]`, out, depth + 1);
  for (const [name, raw] of Object.entries<Json>(s.properties ?? {})) {
    const p = resolve(spec, raw);
    const key = prefix ? `${prefix}.${name}` : name;
    out.set(key, { type: p.type ?? "object", enum: p.enum, required: (s.required ?? []).includes(name) });
    fields(spec, p, key, out, depth + 1);
  }
  return out;
}

const body = (node: Json | undefined) => node?.content?.["application/json"]?.schema;

function inputs(spec: Json, op: Json): Fields {
  const out = fields(spec, body(resolve(spec, op.requestBody)));
  for (const raw of op.parameters ?? []) {
    const p = resolve(spec, raw);
    out.set(`${p.in}:${p.name}`, { type: p.schema?.type ?? "string", enum: p.schema?.enum, required: !!p.required });
  }
  return out;
}

function response(spec: Json, op: Json): Fields {
  const ok = Object.keys(op.responses ?? {}).find((c) => c.startsWith("2"));
  return ok ? fields(spec, body(resolve(spec, op.responses[ok]))) : new Map();
}

export const scopes = (op: Json): string[] => op["x-required-scopes"] ?? [];

export function breakingChanges(base: Json, next: Json): Finding[] {
  const found: Finding[] = [];
  const after = operations(next);
  for (const [op, before] of operations(base)) {
    const add = (kind: Finding["kind"], detail: string, field?: string) =>
      found.push({ kind, category: "breaking", op, field, detail });
    const now = after.get(op);
    if (!now) {
      add("operation-removed", "operation no longer exists");
      continue;
    }
    const oldOut = response(base, before);
    const newOut = response(next, now);
    for (const [name, f] of oldOut) {
      const g = newOut.get(name);
      if (!g) add("response-field-removed", `response field ${name} is gone`, name);
      else if (g.type !== f.type) add("field-type-changed", `response ${name}: ${f.type} -> ${g.type}`, name);
    }
    const oldIn = inputs(base, before);
    for (const [name, g] of inputs(next, now)) {
      const f = oldIn.get(name);
      if (g.required && !f?.required) add("required-input-added", `${name} is now required`, name);
      if (!f) continue;
      if (f.type !== g.type) add("field-type-changed", `input ${name}: ${f.type} -> ${g.type}`, name);
      const lost = (f.enum ?? []).filter((v) => g.enum && !g.enum.includes(v));
      if (lost.length) add("enum-narrowed", `${name} no longer accepts ${lost.join(", ")}`, name);
    }
    const added = scopes(now).filter((s) => !scopes(before).includes(s));
    if (added.length) add("scope-changed", `callers now need scope ${added.join(", ")}`);
  }
  return found;
}

/** Gateway standards, checked on operations the change touches so old debt does not block unrelated work. */
export function standardViolations(base: Json, next: Json): Finding[] {
  const found: Finding[] = [];
  const before = operations(base);
  for (const [op, now] of operations(next)) {
    const prev = before.get(op);
    if (prev && JSON.stringify(prev) === JSON.stringify(now)) continue;
    const add = (kind: Finding["kind"], detail: string) => found.push({ kind, category: "standard", op, detail });
    const security = now.security ?? next.security ?? [];
    if (!security.length) add("missing-auth", "no security requirement");
    if (!scopes(now).length) add("missing-scope", "no x-required-scopes for the gateway to enforce");
    if (!now["x-rate-limit"]) add("missing-rate-limit", "no x-rate-limit");
    const params = (now.parameters ?? []).map((p: Json) => resolve(next, p).name);
    if (op.startsWith("POST ") && !params.includes("Idempotency-Key")) add("missing-idempotency", "POST without Idempotency-Key");
    if (now.deprecated && !now["x-sunset"]) add("deprecation-without-sunset", "deprecated without an x-sunset date");
  }
  return found;
}
