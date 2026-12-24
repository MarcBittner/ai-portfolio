import {
  buildSchema, getArgumentValues, getDirectiveValues, getNamedType, getVariableValues, GraphQLError, isAbstractType, isCompositeType, isInputObjectType,
  isNonNullType, isObjectType, Kind, typeFromAST, type DocumentNode, type FragmentDefinitionNode, type GraphQLCompositeType, type GraphQLInputType,
  type GraphQLObjectType, type GraphQLSchema, type OperationDefinitionNode, type SelectionSetNode,
} from "graphql";
import { ACTIONS } from "../grants.ts";
import { typeDefs } from "./schema.ts";

/** Where an object is. `null` means: known only while reading. */
export interface Place { graph?: string | null; environment?: string | null; part?: string | null }
type Source = { graph?: string; environment?: string; part?: string };
interface Rule { needs?: Source & { action: string }; at?: Source & { ref?: string; each?: "GRAPH" | "ENVIRONMENT" | "PART" | "ANY" } }

const LOCATED = ["Graph", "Environment", "Part", "UsageReport", "Readable", "Found"];
const rulesOf = new WeakMap<GraphQLSchema, Map<string, Rule>>();

export function buildPlatformSchema(sdl: string): GraphQLSchema {
  const schema = buildSchema(sdl);
  const problems = checkRules(schema);
  if (problems.length) throw new Error(`The schema has holes: ${problems.join("; ")}`);
  return schema;
}

export function checkRules(schema: GraphQLSchema): string[] {
  const problems: string[] = [], rules = new Map<string, Rule>();
  const dir = (n: string) => schema.getDirective(n)!;
  for (const type of Object.values(schema.getTypeMap())) {
    if (type.name.startsWith("__") || !("getFields" in type) || isInputObjectType(type)) continue;
    for (const f of Object.values(type.getFields())) {
      const name = `${type.name}.${f.name}`, node = f.astNode!;
      const needs = getDirectiveValues(dir("needs"), node) as Rule["needs"], open = getDirectiveValues(dir("open"), node), at = getDirectiveValues(dir("at"), node) as Rule["at"];
      if (!isObjectType(type)) {
        if (needs || open) problems.push(`${name} is on an interface: the rule belongs on the real type`);
        continue;
      }
      if (!needs && !open) problems.push(`${name} has no rule`);
      if (needs && open) problems.push(`${name} is open and protected`);
      if (needs && !(needs.action in ACTIONS)) problems.push(`${name}: unknown action ${needs.action}`);
      if (needs && isNonNullType(f.type)) problems.push(`${name} is protected and must be able to be null`);
      if (LOCATED.includes(getNamedType(f.type).name) && !at) problems.push(`${name} needs @at`);
      for (const path of [needs?.graph, needs?.environment, needs?.part, at?.graph, at?.environment, at?.part, at?.ref]) {
        if (path === undefined) continue;
        const [arg, field] = path.split(".");
        const a = f.args.find((x) => x.name === arg), inner = a && getNamedType(a.type as GraphQLInputType);
        if (!a || (field && !(isInputObjectType(inner) && inner.getFields()[field]))) problems.push(`${name}: there is no argument ${path}`);
      }
      rules.set(name, { needs, at });
    }
  }
  rulesOf.set(schema, rules);
  return problems;
}

function values(args: Record<string, unknown>, path: string): string[] {
  let now: unknown[] = [args];
  for (const step of path.split(".")) now = now.flatMap((v) => (v as Record<string, unknown>)?.[step] ?? []);
  return now.map(String);
}

function move(from: Place, src: Source, args: Record<string, unknown>): Place[] {
  let out: Place[] = [from];
  if (src.graph) out = values(args, src.graph).map((graph) => ({ graph }));
  if (src.environment) out = out.flatMap((p) => values(args, src.environment!).map((environment) => ({ graph: p.graph, environment })));
  if (src.part) out = out.flatMap((p) => values(args, src.part!).map((part) => ({ graph: p.graph, environment: p.environment, part })));
  return out;
}

export function resourceOf(action: string, p: Place): string | null {
  const level = ACTIONS[action];
  if (level === "org") return "org";
  if (p.graph == null || p.environment == null) return null;
  if (level === "environment") return `${p.graph}/${p.environment}`;
  return p.part == null ? null : `${p.graph}/${p.environment}/${p.part}`;
}

/** The resources one field touches, worked out the same way before running and while reading. */
export function resourcesOfField(rule: Rule, place: Place, args: Record<string, unknown>): (string | null)[] {
  return rule.needs ? move(place, rule.needs, args).map((p) => resourceOf(rule.needs!.action, p)) : [];
}
export const ruleOf = (schema: GraphQLSchema, type: string, field: string) => rulesOf.get(schema)!.get(`${type}.${field}`);

const REF = /^(part|usage):([a-z0-9-]+)\/([a-z0-9-]+)(?:\/([a-z0-9-]+))?$/;
export function readRef(ref: string): { type: "Part" | "UsageReport"; place: Place } | null {
  const m = REF.exec(ref);
  if (!m || (m[1] === "part") !== (m[4] !== undefined)) return null;
  return { type: m[1] === "part" ? "Part" : "UsageReport", place: { graph: m[2], environment: m[3], ...(m[4] ? { part: m[4] } : {}) } };
}

export interface Need { action: string; resource: string; path: (string | number)[]; line: number }
export interface Later { action: string; path: (string | number)[]; line: number }
export interface WorkedOut { kind: "query" | "mutation"; name: string; needs: Need[]; later: Later[] }

const MAX_FIELDS = 3000;

/** Every (action, resource) an operation needs, before anything runs. */
export function workOut(schema: GraphQLSchema, document: DocumentNode, variables: Record<string, unknown>, operationName?: string | null): WorkedOut {
  const ops = document.definitions.filter((d): d is OperationDefinitionNode => d.kind === Kind.OPERATION_DEFINITION);
  const op = operationName ? ops.find((o) => o.name?.value === operationName) : ops.length === 1 ? ops[0] : undefined;
  if (!op || op.operation === "subscription") throw new GraphQLError("Name one query or mutation to run.");
  const fragments = new Map(document.definitions.filter((d): d is FragmentDefinitionNode => d.kind === Kind.FRAGMENT_DEFINITION).map((f) => [f.name.value, f]));
  const got = getVariableValues(schema, op.variableDefinitions ?? [], variables);
  if (got.errors) throw got.errors[0]!;
  const vars = got.variableValues, skip = schema.getDirective("skip")!, include = schema.getDirective("include")!;

  const needs = new Map<string, Need>(), later = new Map<string, Later>();
  let budget = MAX_FIELDS;

  const walk = (set: SelectionSetNode, types: readonly GraphQLObjectType[], places: Place[], path: string[]) => {
    for (const node of set.selections) {
      if (--budget < 0) throw new GraphQLError("The operation is too large to check.");
      if (getDirectiveValues(skip, node, vars)?.if === true || getDirectiveValues(include, node, vars)?.if === false) continue;
      if (node.kind !== Kind.FIELD) {
        const f = node.kind === Kind.FRAGMENT_SPREAD ? fragments.get(node.name.value) : node;
        if (!f) throw new GraphQLError("Unknown fragment.");
        const on = f.typeCondition ? (typeFromAST(schema, f.typeCondition) as GraphQLCompositeType) : null;
        const fits = on ? types.filter((t) => t === on || (isAbstractType(on) && schema.isSubType(on, t))) : types;
        if (fits.length) walk(f.selectionSet, fits, places, path);
        continue;
      }
      if (node.name.value.startsWith("__")) continue;
      const here = [...path, node.alias?.value ?? node.name.value], line = node.loc?.startToken.line ?? 0;
      for (const type of types) {
        const field = type.getFields()[node.name.value];
        if (!field) throw new GraphQLError(`${type.name} has no field ${node.name.value}.`);
        const rule = ruleOf(schema, type.name, field.name)!, args = getArgumentValues(field, node, vars);
        for (const place of places) for (const resource of resourcesOfField(rule, place, args)) {
          const action = rule.needs!.action;
          if (resource === null) later.set(`${action} ${here.join(".")}`, { action, path: here, line });
          else if (!needs.has(`${action} ${resource}`)) needs.set(`${action} ${resource}`, { action, resource, path: here, line });
        }
        if (!node.selectionSet) continue;
        const next = getNamedType(field.type);
        if (!isCompositeType(next)) continue;
        let below = places.flatMap((p) => move(p, { ...rule.needs, ...rule.at }, args));
        let into: readonly GraphQLObjectType[] = isAbstractType(next) ? schema.getPossibleTypes(next) : [next];
        if (rule.at?.each) below = below.map((p) => unknownFrom(p, rule.at!.each!));
        if (rule.at?.ref) {
          const refs = values(args, rule.at.ref).map(readRef);
          below = refs.flatMap((r) => (r ? [r.place] : []));
          into = into.filter((t) => refs.some((r) => r?.type === t.name));
        }
        if (into.length && below.length) walk(node.selectionSet, into, below, here);
      }
    }
  };
  const root = op.operation === "query" ? schema.getQueryType()! : schema.getMutationType()!;
  walk(op.selectionSet, [root], [{}], []);
  return { kind: op.operation, name: op.name?.value ?? "unnamed", needs: [...needs.values()], later: [...later.values()] };
}

function unknownFrom(p: Place, each: "GRAPH" | "ENVIRONMENT" | "PART" | "ANY"): Place {
  if (each === "GRAPH" ) return { graph: null };
  if (each === "ENVIRONMENT") return { graph: p.graph, environment: null };
  if (each === "PART") return { graph: p.graph, environment: p.environment, part: null };
  return { graph: null, environment: null, part: null };
}
export const platformSchema = buildPlatformSchema(typeDefs);
