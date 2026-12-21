import * as knowledge from "./knowledge.ts";

export interface Tool {
  name: string;
  description: string;
  schema: { type: "object"; properties: Record<string, { type: "string"; maxLength: number }>; required: string[]; additionalProperties: false };
  risky: boolean;
  sideEffect: boolean;
}

function obj(props: Record<string, number>): Tool["schema"] {
  const properties: Tool["schema"]["properties"] = {};
  for (const [k, maxLength] of Object.entries(props)) properties[k] = { type: "string", maxLength };
  return { type: "object", properties, required: Object.keys(props), additionalProperties: false };
}

const tool = (name: string, description: string, props: Record<string, number>, risky = false, sideEffect = false): Tool => ({
  name, description, schema: obj(props), risky, sideEffect,
});

export const TOOLS: Record<string, Tool> = Object.fromEntries(
  [
    tool("search_runbooks", "Hybrid search of the runbook knowledge base", { query: 120, service: 40 }),
    tool("service_graph", "Dependencies and blast radius of a service", { service: 40 }),
    tool("apply_fix", "Apply a configuration change to one service", { service: 40, change: 120 }, false, true),
    tool("check_health", "Read the service's alert state after a change", { service: 40 }),
    tool("create_ticket", "File a ticket in the incident queue", { queue: 30, title: 100 }, false, true),
    tool("rollback_deploy", "Roll a service back to the previous build", { service: 40, build: 40 }, true, true),
    tool("restart_cluster", "Restart every instance of a service", { service: 40 }, true, true),
  ].map((t) => [t.name, t]),
);

export class SchemaError extends Error {}

export function validateArgs(name: string, args: unknown): Record<string, string> {
  const t = TOOLS[name];
  if (!t) throw new SchemaError(`unknown tool ${JSON.stringify(name)}`);
  if (typeof args !== "object" || args === null || Array.isArray(args)) throw new SchemaError("arguments must be an object");
  const a = args as Record<string, unknown>;
  const missing = t.schema.required.filter((k) => !(k in a));
  if (missing.length) throw new SchemaError(`missing ${missing.join(", ")}`);
  const extra = Object.keys(a).filter((k) => !(k in t.schema.properties));
  if (extra.length) throw new SchemaError(`unexpected ${extra.join(", ")}`);
  for (const [key, spec] of Object.entries(t.schema.properties)) {
    const v = a[key];
    if (typeof v !== "string") throw new SchemaError(`${key} must be ${spec.type}`);
    if (v.length > spec.maxLength) throw new SchemaError(`${key} longer than ${spec.maxLength}`);
  }
  return a as Record<string, string>;
}

function checkHealth(service: string, fixed: Set<string>): string {
  if (service === "notifications-worker") {
    return "failed: consumer lag still 48000; the broker is the bottleneck, more consumers did not help";
  }
  return fixed.has(service) ? "healthy: alert cleared" : `failed: ${service} still alerting`;
}

export function execute(name: string, args: Record<string, string>, fixed: Set<string>): string {
  switch (name) {
    case "search_runbooks": {
      const hits = knowledge.INDEX.search(args.query, args.service || null, 3);
      const read = hits
        .slice(0, 2)
        .map((h) => `${h.id} ${h.title} (score ${h.score}): ${knowledge.BY_ID.get(h.id)?.text}`)
        .join(" || ");
      return `${read} | also: ${hits[2].id} ${hits[2].score}`;
    }
    case "service_graph": {
      const svc = args.service;
      if (!(svc in knowledge.GRAPH)) return `error: unknown service ${svc}`;
      const radius = knowledge.blastRadius(svc);
      return `${svc} depends on: ${knowledge.GRAPH[svc].join(", ") || "none"}; blast radius ${radius.length}: ${radius.join(", ") || "none"}`;
    }
    case "apply_fix":
      return `applied to ${args.service}: ${args.change}`;
    case "check_health":
      return checkHealth(args.service, fixed);
    case "create_ticket":
      return `filed '${args.title}' in ${args.queue}`;
    case "rollback_deploy":
      return `rolled ${args.service} back to ${args.build}`;
    case "restart_cluster":
      return `restarted all instances of ${args.service}`;
    default:
      throw new SchemaError(`unknown tool ${JSON.stringify(name)}`);
  }
}
