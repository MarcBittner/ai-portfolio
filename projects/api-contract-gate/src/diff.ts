import type { Api, Operation, Schema } from "./spec.js";

export type Severity = "breaking" | "warning" | "safe";
export type Change = {
  id: string;
  kind: string;
  severity: Severity;
  op: string;
  side: "operation" | "param" | "request" | "response";
  field: string;
  message: string;
};

type Add = (kind: string, severity: Severity, side: Change["side"], field: string, message: string) => void;

// Direction matters: a client sends requests and reads responses, so the same edit can be safe on one side only.
function walk(a: Schema, b: Schema, side: "request" | "response", path: string, add: Add) {
  if (a.type !== b.type) {
    add("type-changed", "breaking", side, path, `${side} ${path || "body"} changed type ${a.type} -> ${b.type}`);
    return;
  }
  const lost = (a.enum ?? []).filter((v) => !(b.enum ?? []).includes(v));
  const gained = (b.enum ?? []).filter((v) => !(a.enum ?? []).includes(v));
  if (a.enum && b.enum) {
    if (side === "request" && lost.length) add("enum-narrowed", "breaking", side, path, `request ${path} no longer accepts ${lost.join(", ")}`);
    if (side === "response" && gained.length) add("enum-widened", "breaking", side, path, `response ${path} can now return ${gained.join(", ")}; exhaustive switches in clients miss it`);
  } else if (!a.enum && b.enum && side === "request") {
    add("enum-narrowed", "breaking", side, path, `request ${path} is now limited to ${b.enum.join(", ")}`);
  }
  if (a.type === "array") walk(a.items!, b.items!, side, `${path}[]`, add);
  if (a.type !== "object") return;
  const join = (k: string) => (path ? `${path}.${k}` : k);
  for (const [k, av] of Object.entries(a.properties!)) {
    const bv = b.properties![k];
    if (!bv) {
      add("field-removed", "breaking", side, join(k), `${side} field ${join(k)} was removed`);
      continue;
    }
    const was = a.required.includes(k), now = b.required.includes(k);
    if (side === "request" && !was && now) add("became-required", "breaking", side, join(k), `request field ${join(k)} is now required`);
    if (side === "response" && was && !now) add("became-optional", "breaking", side, join(k), `response field ${join(k)} may now be missing`);
    walk(av, bv, side, join(k), add);
  }
  for (const k of Object.keys(b.properties!)) {
    if (a.properties![k]) continue;
    if (side === "request" && b.required.includes(k)) add("required-added", "breaking", side, join(k), `new required request field ${join(k)}`);
    else add("field-added", "safe", side, join(k), `new ${side} field ${join(k)}`);
  }
}

export function diff(base: Api, head: Api, today = new Date().toISOString().slice(0, 10)): Change[] {
  const out: Change[] = [];
  const adder = (op: Operation): Add => (kind, severity, side, field, message) => {
    out.push({ id: `c${out.length + 1}`, kind, severity, op: op.id, side, field, message: `${op.id}: ${message}` });
  };
  const key = (o: Operation) => `${o.method} ${o.path}`;
  const after = new Map(head.ops.map((o) => [key(o), o]));
  const before = new Set(base.ops.map(key));
  for (const a of base.ops) {
    const add = adder(a);
    const b = after.get(key(a));
    if (!b) {
      const retired = a.deprecated && a.sunset !== undefined && a.sunset <= today;
      add("op-removed", retired ? "warning" : "breaking", "operation", "", retired ? `removed after its sunset date ${a.sunset}` : `${key(a)} was removed without a passed sunset date`);
      continue;
    }
    if (a.id !== b.id) add("op-renamed", "breaking", "operation", "", `operationId changed to ${b.id}, which renames the client method`);
    if (a.scope !== b.scope) add("scope-changed", "breaking", "operation", "", `required scope changed ${a.scope || "none"} -> ${b.scope || "none"}`);
    if (b.rateLimit && (!a.rateLimit || b.rateLimit < a.rateLimit)) add("limit-lowered", "warning", "operation", "", `rate limit lowered ${a.rateLimit || "none"} -> ${b.rateLimit}/min`);
    if (!a.deprecated && b.deprecated) add("deprecated", "warning", "operation", "", `marked deprecated${b.sunset ? `, sunset ${b.sunset}` : ""}`);
    for (const p of a.params) {
      const q = b.params.find((x) => x.name === p.name && x.in === p.in);
      if (!q) add("param-removed", "breaking", "param", p.name, `parameter ${p.name} was removed`);
      else {
        if (!p.required && q.required) add("param-required", "breaking", "param", p.name, `parameter ${p.name} is now required`);
        if (p.schema.type !== q.schema.type) add("param-type", "breaking", "param", p.name, `parameter ${p.name} changed type`);
      }
    }
    for (const q of b.params) {
      if (a.params.some((p) => p.name === q.name && p.in === q.in)) continue;
      add(q.required ? "param-added-required" : "param-added", q.required ? "breaking" : "safe", "param", q.name, `new ${q.required ? "required" : "optional"} parameter ${q.name}`);
    }
    if (a.body && b.body) walk(a.body, b.body, "request", "", add);
    else if (!a.body && b.body?.required.length) add("required-added", "breaking", "request", "", "now requires a request body");
    else if (a.body && !b.body) add("field-removed", "breaking", "request", "", "request body was removed");
    if (a.response && b.response) walk(a.response, b.response, "response", "", add);
    else if (a.response && !b.response) add("field-removed", "breaking", "response", "", "response body was removed");
  }
  for (const b of head.ops) if (!before.has(key(b))) adder(b)("op-added", "safe", "operation", "", `new operation ${key(b)}`);
  return out;
}

export function lint(api: Api): string[] {
  const out: string[] = [];
  for (const o of api.ops) {
    if (!o.path.startsWith("/v")) out.push(`${o.id}: path has no version prefix`);
    if (!o.scope) out.push(`${o.id}: no x-scope, the gateway would not know who may call it`);
    if (!o.rateLimit) out.push(`${o.id}: no x-ratelimit`);
    if (!/^[a-z]+[A-Z]/.test(o.id) && !/^[a-z]+$/.test(o.id)) out.push(`${o.id}: operationId should be camelCase verb + noun`);
    if (o.method === "GET" && o.response?.properties?.items && !o.response.properties.nextCursor) out.push(`${o.id}: list without nextCursor pagination`);
    if (o.deprecated && !o.sunset) out.push(`${o.id}: deprecated without x-sunset`);
  }
  return out;
}
