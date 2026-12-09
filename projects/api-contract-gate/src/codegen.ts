import type { Api, Operation, Schema } from "./spec.js";

export function tsType(s: Schema, indent = "  "): string {
  if (s.enum) return s.enum.map((v) => JSON.stringify(v)).join(" | ");
  if (s.type === "integer") return "number";
  if (s.type === "array") return `Array<${tsType(s.items!, indent)}>`;
  if (s.type !== "object") return s.type;
  const rows = Object.entries(s.properties!).map(([k, v]) => `${indent}${k}${s.required.includes(k) ? "" : "?"}: ${tsType(v, indent + "  ")};`);
  return rows.length ? `{\n${rows.join("\n")}\n${indent.slice(2)}}` : "Record<string, unknown>";
}

const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

function input(op: Operation): Schema | undefined {
  if (!op.params.length && !op.body) return undefined;
  const properties: Record<string, Schema> = {};
  const required: string[] = [];
  for (const p of op.params) {
    properties[p.name] = p.schema;
    if (p.required) required.push(p.name);
  }
  if (op.body) {
    properties.body = op.body;
    required.push("body");
  }
  return { type: "object", properties, required };
}

export function client(api: Api): string {
  const types: string[] = [];
  const methods: string[] = [];
  for (const op of api.ops) {
    const inp = input(op);
    if (inp) types.push(`export type ${cap(op.id)}Input = ${tsType(inp)};`);
    types.push(`export type ${cap(op.id)}Result = ${op.response ? tsType(op.response) : "void"};`);
    const arg = inp ? `input: ${cap(op.id)}Input` : "";
    const url = op.path.replace(/\{(\w+)\}/g, (_, n) => `\${encodeURIComponent(String(input.${n}))}`);
    const query = op.params.filter((p) => p.in === "query").map((p) => `${p.name}: input.${p.name}`);
    methods.push(
      `    ${op.id}: (${arg}): Promise<${cap(op.id)}Result> =>\n      send(${JSON.stringify(op.method)}, \`${url}\`, ${query.length ? `{ ${query.join(", ")} }` : "{}"}${op.body ? ", input.body" : ""}) as Promise<${cap(op.id)}Result>,`,
    );
  }
  return [
    `// Generated from ${JSON.stringify(api.title)} ${JSON.stringify(api.version)}. Do not edit.`,
    ...types,
    "export type Send = (method: string, path: string, query: Record<string, unknown>, body?: unknown) => Promise<unknown>;",
    "export function createClient(send: Send) {",
    "  return {",
    ...methods,
    "  };",
    "}",
    "export type Client = ReturnType<typeof createClient>;",
    "",
  ].join("\n");
}

export function routes(api: Api) {
  return api.ops.map((o) => ({
    match: `${o.method} ${o.path.replace(/\{(\w+)\}/g, ":$1")}`,
    upstream: `${o.path.split("/")[2] ?? "root"}-service`,
    auth: o.scope || "DENY (no scope declared)",
    ratePerMinute: o.rateLimit || null,
    ...(o.deprecated ? { headers: { Deprecation: "true", ...(o.sunset ? { Sunset: o.sunset } : {}) } } : {}),
  }));
}

export function mcpTools(api: Api) {
  const json = (s: Schema): object => ({
    type: s.type,
    ...(s.enum ? { enum: s.enum } : {}),
    ...(s.items ? { items: json(s.items) } : {}),
    ...(s.properties ? { properties: Object.fromEntries(Object.entries(s.properties).map(([k, v]) => [k, json(v)])), required: s.required } : {}),
  });
  return api.ops.map((o) => ({
    name: o.id.replace(/([A-Z])/g, "_$1").toLowerCase(),
    description: `${o.method} ${o.path} (scope ${o.scope || "none"})${o.deprecated ? " DEPRECATED" : ""}`,
    inputSchema: json(input(o) ?? { type: "object", properties: {}, required: [] }),
    annotations: { readOnlyHint: o.method === "GET", destructiveHint: o.method === "DELETE" },
  }));
}
