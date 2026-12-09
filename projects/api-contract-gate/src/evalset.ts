import { readFileSync } from "node:fs";
import { stringify } from "yaml";
import { runGate } from "./gate.js";
import { parseDoc } from "./spec.js";

type Case = { name: string; expect: "breaking" | "safe"; edit: (d: any) => void };

const svc = (d: any) => d.components.schemas.Service;
const list = (d: any) => d.paths["/v1/services"].get;
const create = (d: any) => d.paths["/v1/services"].post;
const body = (d: any) => create(d).requestBody.content["application/json"].schema;
const usage = (d: any) => d.paths["/v1/services/{serviceId}/usage"].get;
const usageOut = (d: any) => usage(d).responses["200"].content["application/json"].schema;

export const CASES: Case[] = [
  { name: "remove response field", expect: "breaking", edit: (d) => delete svc(d).properties.endpoint },
  { name: "response field becomes optional", expect: "breaking", edit: (d) => (svc(d).required = ["id", "name", "region"]) },
  { name: "response enum gains a value", expect: "breaking", edit: (d) => svc(d).properties.state.enum.push("idle") },
  { name: "request enum loses a value", expect: "breaking", edit: (d) => (body(d).properties.tier.enum = ["production"]) },
  { name: "new required request field", expect: "breaking", edit: (d) => { body(d).properties.plan = { type: "string" }; body(d).required.push("plan"); } },
  { name: "optional request field becomes required", expect: "breaking", edit: (d) => body(d).required.push("tier") },
  { name: "new required parameter", expect: "breaking", edit: (d) => list(d).parameters.push({ name: "org", in: "query", required: true, schema: { type: "string" } }) },
  { name: "parameter removed", expect: "breaking", edit: (d) => (list(d).parameters = []) },
  { name: "field type changed", expect: "breaking", edit: (d) => (usageOut(d).properties.storageGb = { type: "string" }) },
  { name: "operation removed", expect: "breaking", edit: (d) => delete d.paths["/v1/services/{serviceId}/usage"] },
  { name: "operationId renamed", expect: "breaking", edit: (d) => (usage(d).operationId = "readUsage") },
  { name: "auth scope changed", expect: "breaking", edit: (d) => (list(d)["x-scope"] = "services:admin") },
  { name: "new optional response field", expect: "safe", edit: (d) => (svc(d).properties.createdAt = { type: "string" }) },
  { name: "new optional request field", expect: "safe", edit: (d) => (body(d).properties.note = { type: "string" }) },
  { name: "new optional parameter", expect: "safe", edit: (d) => list(d).parameters.push({ name: "limit", in: "query", schema: { type: "integer" } }) },
  { name: "request enum gains a value", expect: "safe", edit: (d) => body(d).properties.tier.enum.push("scale") },
  { name: "rate limit raised", expect: "safe", edit: (d) => (list(d)["x-ratelimit"] = 900) },
  { name: "new operation", expect: "safe", edit: (d) => (d.paths["/v1/regions"] = { get: { operationId: "listRegions", "x-scope": "services:read", "x-ratelimit": 60 } }) },
  { name: "response enum loses a value", expect: "safe", edit: (d) => (svc(d).properties.state.enum = ["provisioning", "running"]) },
];

export function runEval(base = readFileSync("samples/base.yaml", "utf8")) {
  const rows = CASES.map((c) => {
    const doc = parseDoc(base);
    // The parsed doc is edited in place; $ref keeps shared schemas shared.
    c.edit(doc);
    const r = runGate(base, stringify(doc, { aliasDuplicateObjects: false }));
    const got = r.breaking ? "breaking" : "safe";
    return { name: c.name, expect: c.expect, got, compileCaught: r.errors.length > 0, ok: got === c.expect };
  });
  const per = (k: "breaking" | "safe") => {
    const of = rows.filter((r) => r.expect === k);
    return { correct: of.filter((r) => r.ok).length, total: of.length };
  };
  const breaking = rows.filter((r) => r.expect === "breaking");
  return { rows, breaking: per("breaking"), safe: per("safe"), compileOnly: { caught: breaking.filter((r) => r.compileCaught).length, total: breaking.length } };
}
