import { parse } from "yaml";

export type Schema = {
  type: "string" | "number" | "integer" | "boolean" | "array" | "object";
  enum?: string[];
  items?: Schema;
  properties?: Record<string, Schema>;
  required: string[];
};
export type Param = { name: string; in: "path" | "query"; required: boolean; schema: Schema };
export type Operation = {
  id: string;
  method: string;
  path: string;
  scope: string;
  rateLimit: number;
  deprecated: boolean;
  sunset?: string;
  params: Param[];
  body?: Schema;
  response?: Schema;
};
export type Api = { title: string; version: string; ops: Operation[] };

export class SpecError extends Error {}

const METHODS = ["get", "post", "put", "patch", "delete"];
// Names reach generated TypeScript as identifiers, so anything else is rejected.
const IDENT = /^[A-Za-z_][A-Za-z0-9_]{0,63}$/;

export function parseDoc(text: string): any {
  if (text.length > 64_000) throw new SpecError("spec is larger than 64 KB");
  let doc: any;
  try {
    doc = parse(text, { maxAliasCount: 20 });
  } catch (e) {
    throw new SpecError(`not valid YAML/JSON: ${(e as Error).message.split("\n")[0]}`);
  }
  if (!doc || typeof doc !== "object" || typeof doc.paths !== "object" || !doc.paths) throw new SpecError("spec needs a `paths` object");
  return doc;
}

export function load(doc: any): Api {
  let budget = 3000;
  const schema = (node: any, depth: number): Schema => {
    if (--budget < 0 || depth > 8) throw new SpecError("schema is too large or recursive");
    if (node?.$ref) {
      const name = String(node.$ref).replace("#/components/schemas/", "");
      const target = doc.components?.schemas?.[name];
      if (!target) throw new SpecError(`unknown $ref ${node.$ref}`);
      return schema(target, depth + 1);
    }
    const type = node?.type ?? (node?.properties ? "object" : "string");
    if (!["string", "number", "integer", "boolean", "array", "object"].includes(type)) throw new SpecError(`unsupported type ${type}`);
    const out: Schema = { type, required: Array.isArray(node?.required) ? node.required.map(String) : [] };
    if (Array.isArray(node?.enum)) out.enum = node.enum.map(String);
    if (type === "array") out.items = schema(node.items ?? { type: "string" }, depth + 1);
    if (type === "object") {
      out.properties = Object.fromEntries(
        Object.entries(node?.properties ?? {}).map(([k, v]) => {
          if (!IDENT.test(k)) throw new SpecError(`property name not allowed: ${k}`);
          return [k, schema(v, depth + 1)];
        }),
      );
    }
    return out;
  };
  const ops: Operation[] = [];
  const ids = new Set<string>();
  for (const [path, item] of Object.entries<any>(doc.paths)) {
    if (!/^\/[A-Za-z0-9_\-/{}.]{0,200}$/.test(path)) throw new SpecError(`path not allowed: ${path}`);
    for (const method of METHODS) {
      const op = item?.[method];
      if (!op) continue;
      const id = String(op.operationId ?? "");
      if (!IDENT.test(id)) throw new SpecError(`${method.toUpperCase()} ${path} needs a plain operationId`);
      if (ids.has(id)) throw new SpecError(`duplicate operationId ${id}`);
      ids.add(id);
      const json = (c: any) => c?.content?.["application/json"]?.schema;
      const ok = op.responses?.["200"] ?? op.responses?.["201"];
      ops.push({
        id,
        method: method.toUpperCase(),
        path,
        scope: String(op["x-scope"] ?? ""),
        rateLimit: Number(op["x-ratelimit"] ?? 0),
        deprecated: op.deprecated === true,
        sunset: op["x-sunset"] ? String(op["x-sunset"]) : undefined,
        params: (op.parameters ?? []).map((p: any): Param => {
          if (!IDENT.test(String(p?.name))) throw new SpecError(`parameter name not allowed: ${p?.name}`);
          return { name: p.name, in: p.in === "path" ? "path" : "query", required: p.required === true || p.in === "path", schema: schema(p.schema ?? {}, 0) };
        }),
        body: json(op.requestBody) ? schema(json(op.requestBody), 0) : undefined,
        response: json(ok) ? schema(json(ok), 0) : undefined,
      });
    }
  }
  if (!ops.length) throw new SpecError("spec has no operations");
  if (ops.length > 60) throw new SpecError("more than 60 operations");
  return { title: String(doc.info?.title ?? "API"), version: String(doc.info?.version ?? "0"), ops };
}

export const loadText = (text: string): Api => load(parseDoc(text));
