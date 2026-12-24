import { defaultFieldResolver, GraphQLError, isObjectType, type GraphQLFieldResolver, type GraphQLSchema } from "graphql";
import type { Pair } from "../grants.ts";
import { readRef, resourcesOfField, ruleOf, type Place } from "./access.ts";
import { StoreError, type AuditEntry, type Changes, type Platform } from "./store.ts";

export interface Context {
  platform: Platform;
  changes: Changes | null;
  auditLog: (first: number) => AuditEntry[] | Promise<AuditEntry[]>;
  /** Throws when the caller may not. Called for every protected field, with the resource of the real object. */
  check: (pair: Pair) => void;
}
interface Located { __typename: string; at: Place }

const graph = (at: Place): Located => ({ __typename: "Graph", at });
const environment = (at: Place): Located => ({ __typename: "Environment", at });
const part = (at: Place): Located => ({ __typename: "Part", at });
const usage = (at: Place): Located => ({ __typename: "UsageReport", at });

type R = GraphQLFieldResolver<any, Context>;
const resolvers: Record<string, Record<string, R>> = {
  Query: {
    graph: (_s, a, c) => (c.platform.graphs.has(a.id as string) ? graph({ graph: a.id as string }) : null),
    graphs: (_s, _a, c) => [...c.platform.graphs.keys()].map((g) => graph({ graph: g })),
    node: (_s, a, c) => {
      const r = readRef(a.ref as string);
      if (!r || !c.platform.environment(r.place)) return null;
      if (r.type === "Part") return c.platform.part(r.place) ? part(r.place) : null;
      return usage(r.place);
    },
    find: (_s, a, c) => {
      const u = c.platform.universe(), has = (r: string) => r.includes(a.text as string);
      const place = (r: string): Place => { const [g, e, p] = r.split("/"); return { graph: g, environment: e, ...(p ? { part: p } : {}) }; };
      return [...u["schema.read"]!.filter(has).map((r) => part(place(r))), ...u["usage.read"]!.filter(has).map((r) => usage(place(r)))];
    },
    auditLog: (_s, a, c) => c.auditLog(Math.min(Math.max(a.first as number, 1), 200)),
  },
  Graph: {
    id: (s) => s.at.graph,
    environments: (s, _a, c) => [...c.platform.graphs.get(s.at.graph)!.keys()].sort().map((e) => environment({ graph: s.at.graph, environment: e })),
    environment: (s, a, c) => { const at = { graph: s.at.graph, environment: a.name as string }; return c.platform.environment(at) ? environment(at) : null; },
  },
  Environment: {
    name: (s) => s.at.environment,
    graph: (s) => graph({ graph: s.at.graph }),
    parts: (s, _a, c) => [...c.platform.environment(s.at)!.parts.keys()].sort().map((p) => part({ ...s.at, part: p })),
    part: (s, a, c) => { const at = { ...s.at, part: a.name as string }; return c.platform.part(at) ? part(at) : null; },
    usage: (s) => usage({ graph: s.at.graph, environment: s.at.environment }),
  },
  Part: {
    ref: (s) => `part:${s.at.graph}/${s.at.environment}/${s.at.part}`,
    name: (s) => s.at.part,
    version: (s, _a, c) => c.platform.part(s.at)!.version,
    environment: (s) => environment({ graph: s.at.graph, environment: s.at.environment }),
    schema: (s, _a, c) => c.platform.part(s.at)!.schema,
    document: (s, _a, c) => c.platform.part(s.at)!.schema,
  },
  UsageReport: {
    ref: (s) => `usage:${s.at.graph}/${s.at.environment}`,
    requests: (s, _a, c) => c.platform.usage.get(`${s.at.graph}/${s.at.environment}`) ?? 0,
    document: (s, _a, c) => `${c.platform.usage.get(`${s.at.graph}/${s.at.environment}`) ?? 0} requests reported for ${s.at.graph}/${s.at.environment}`,
  },
  Mutation: {
    checkPart: (_s, a, c) => c.changes!.check(a as Place, a.schema as string),
    publishPart: (_s, a, c) => published(c, a as Place, a.schema as string),
    publishParts: (_s, a, c) => (a.environments as string[]).flatMap((e) =>
      (a.parts as { part: string; schema: string }[]).map((p) => published(c, { graph: a.graph as string, environment: e, part: p.part }, p.schema))),
    createEnvironment: (_s, a, c) => { c.changes!.createEnvironment(a.graph as string, a.name as string); return { environment: environment({ graph: a.graph as string, environment: a.name as string }) }; },
    deleteEnvironment: (_s, a, c) => { c.changes!.deleteEnvironment(a.graph as string, a.name as string); return { deleted: true }; },
    reportUsage: (_s, a, c) => { c.changes!.report(a.graph as string, a.environment as string, a.requests as number); return { accepted: true }; },
    changeRouting: (_s, a, c) => { c.changes!.changeRouting(a.graph as string, a.environment as string, a.url as string); return { environment: environment({ graph: a.graph as string, environment: a.environment as string }) }; },
    inviteMember: (_s, a, c) => { c.changes!.invite(a.email as string); return { email: a.email }; },
    createKey: (_s, a, c) => ({ id: c.changes!.createKey(a.name as string) }),
    revokeKey: (_s, a, c) => { c.changes!.revokeKey(a.id as string); return { id: a.id }; },
  },
};
const published = (c: Context, p: Place, schema: string) => {
  const at = { graph: p.graph, environment: p.environment, part: p.part };
  return { version: c.changes!.publish(at, schema).version, part: part(at) };
};

/** Put the check in front of every protected field, so a resolver cannot forget it. */
export function attachResolvers(schema: GraphQLSchema): GraphQLSchema {
  for (const type of Object.values(schema.getTypeMap())) {
    if (!isObjectType(type) || type.name.startsWith("__")) continue;
    for (const field of Object.values(type.getFields())) {
      const run = resolvers[type.name]?.[field.name] ?? (defaultFieldResolver as R), rule = ruleOf(schema, type.name, field.name)!;
      field.resolve = (source, args, context: Context, info) => {
        if (rule.needs) for (const resource of resourcesOfField(rule, source?.at ?? {}, args)) {
          if (resource === null) throw new GraphQLError("The resource of this field is not known.", { extensions: { code: "RESOURCE_UNKNOWN" } });
          context.check([rule.needs.action, resource]);
        }
        try { return run(source, args, context, info); } catch (e) {
          if (e instanceof StoreError) throw new GraphQLError(e.message, { extensions: { code: e.code } });
          throw e;
        }
      };
    }
  }
  return schema;
}
