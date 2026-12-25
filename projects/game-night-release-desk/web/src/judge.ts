import {
  type ArgumentNode, type DocumentNode, type FieldNode, type FragmentDefinitionNode, type GraphQLInputType,
  type GraphQLNamedType, type GraphQLOutputType, type GraphQLSchema, type OperationDefinitionNode,
  type SelectionSetNode, type ValueNode, GraphQLError, Kind, getNamedType, getNullableType, isAbstractType,
  isEnumType, isInputObjectType, isInterfaceType, isLeafType, isListType, isNonNullType, isObjectType,
  isRequiredArgument, isRequiredInputField, isTypeSubTypeOf, parse, print, typeFromAST, validate,
} from "graphql";

/** refused: the server rejects the request. unreadable: it answers, the app cannot read it. may: only some answers fail. */
export type BreakKind = "refused" | "unreadable" | "may";
export type Break = { kind: BreakKind; at: string; path: string; why: string };
export type Operation = {
  name: string; apps: { app: string; version: string }[]; doc: DocumentNode; source: string;
  node: OperationDefinitionNode; fragments: Map<string, FragmentDefinitionNode>;
};

export function readable(e: unknown): string {
  if (e instanceof GraphQLError) {
    const line = e.locations?.[0]?.line;
    return (line ? `line ${line}: ` : "") + e.message;
  }
  return e instanceof Error ? e.message : String(e);
}

export function readOperations(text: string): Operation[] {
  if (!text.replace(/#.*$/gm, "").trim()) throw new Error("Operations: there is no operation in the text");
  let doc: DocumentNode;
  try {
    doc = parse(text);
  } catch (e) {
    throw new Error(`Operations, ${readable(e)}`);
  }
  const fragments = new Map(doc.definitions.flatMap((d) => (d.kind === Kind.FRAGMENT_DEFINITION ? [[d.name.value, d] as const] : [])));
  const out: Operation[] = [];
  for (const node of doc.definitions) {
    if (node.kind === Kind.FRAGMENT_DEFINITION) continue;
    if (node.kind !== Kind.OPERATION_DEFINITION) throw new Error(`Operations, line ${node.loc?.startToken.line}: only queries, mutations and fragments belong here`);
    const name = node.name?.value ?? "unnamed";
    if (out.some((o) => o.name === name)) throw new Error(`Operations: ${name} is listed twice`);
    let apps: string | undefined;
    for (let t = node.loc?.startToken.prev; t?.kind === "Comment"; t = t.prev) {
      const hit = /^\s*apps:\s*(.+)$/i.exec(t.value);
      if (hit) { apps = hit[1]; break; }
    }
    if (!apps) throw new Error(`Operation ${name}: the line "# apps: name version" above it is missing`);
    const used = [...fragmentsOf(node.selectionSet, fragments)];
    out.push({
      name, node, fragments,
      apps: apps.split(",").map((a) => a.trim()).filter(Boolean).map((a) => {
        const [app = "", version = "*"] = a.split(/\s+/);
        return { app, version };
      }),
      doc: { kind: Kind.DOCUMENT, definitions: [node, ...used] },
      source: [node, ...used].map((n) => text.slice(n.loc!.start, n.loc!.end)).join("\n\n"),
    });
  }
  return out;
}

function fragmentsOf(set: SelectionSetNode, all: Map<string, FragmentDefinitionNode>, seen = new Set<FragmentDefinitionNode>()) {
  for (const s of set.selections) {
    if (s.kind === Kind.FRAGMENT_SPREAD) {
      const f = all.get(s.name.value);
      if (f && !seen.has(f)) { seen.add(f); fragmentsOf(f.selectionSet, all, seen); }
    } else if (s.selectionSet) fragmentsOf(s.selectionSet, all, seen);
  }
  return seen;
}

const SAME_ON_THE_WIRE = new Set(["ID", "String"]);

/** What changes for an app that keeps sending this operation when the server moves from `old` to `next`. */
export function judge(old: GraphQLSchema, next: GraphQLSchema, op: Operation) {
  const breaks: Break[] = [];
  const add = (kind: BreakKind, at: string, path: string, why: string) => {
    if (!breaks.some((b) => b.at === at && b.kind === kind && b.path === path)) breaks.push({ kind, at, path, why });
  };
  const invalidToday = validate(old, op.doc)[0];
  const errors = validate(next, op.doc);
  if (invalidToday) return { breaks, passesValidation: !errors.length, invalidToday: readable(invalidToday) };
  const variables = new Map((op.node.variableDefinitions ?? []).map((v) => [v.variable.name.value, v]));

  function output(o: GraphQLOutputType, n: GraphQLOutputType, at: string, path: string): void {
    if (isNonNullType(o) && !isNonNullType(n)) add("may", at, path, `was always there, can now be missing`);
    const a = getNullableType(o), b = getNullableType(n);
    if (isListType(a) !== isListType(b)) return add("unreadable", at, path, `${isListType(a) ? "was a list" : "was a single value"}, is now ${b}`);
    if (isListType(a) && isListType(b)) return output(a.ofType, b.ofType, at, path);
    if (isEnumType(a) && isEnumType(b)) {
      const known = new Set(a.getValues().map((v) => v.name));
      for (const v of b.getValues()) if (!known.has(v.name)) add("may", `${b.name}.${v.name}`, path, "is a value the app has never seen");
      return;
    }
    const x = a as GraphQLNamedType, y = b as GraphQLNamedType;
    if (isLeafType(x) && isLeafType(y) && x.name !== y.name && !(SAME_ON_THE_WIRE.has(x.name) && SAME_ON_THE_WIRE.has(y.name)) && !(x.name === "String" && isEnumType(y))) {
      const half = (x.name === "Int" && y.name === "Float") || (isEnumType(x) && y.name === "String");
      add(half ? "may" : "unreadable", at, path, `was ${x.name}, is now ${y.name}`);
    }
  }

  function input(o: GraphQLInputType, n: GraphQLInputType, path: string, seen: Set<string>): void {
    const a = getNamedType(o), b = getNamedType(n);
    if (isEnumType(a) && isEnumType(b)) {
      for (const v of a.getValues()) if (!b.getValue(v.name)) add("may", `${a.name}.${v.name}`, path, "is refused if the app sends it");
    }
    if (!isInputObjectType(a) || !isInputObjectType(b) || seen.has(a.name)) return;
    seen.add(a.name);
    const before = a.getFields(), after = b.getFields();
    for (const f of Object.values(after)) {
      const was = before[f.name];
      if (!was) { if (isRequiredInputField(f)) add("refused", `${b.name}.${f.name}`, path, "is required and the app does not send it"); continue; }
      if (isRequiredInputField(f) && !isRequiredInputField(was)) add("may", `${b.name}.${f.name}`, path, "is now required");
      else if (getNamedType(was.type).name !== getNamedType(f.type).name) add("may", `${b.name}.${f.name}`, path, `was ${was.type}, is now ${f.type}`);
      input(was.type, f.type, path, seen);
    }
    for (const name of Object.keys(before)) if (!after[name]) add("may", `${a.name}.${name}`, path, "is refused if the app sends it");
  }

  function literal(v: ValueNode, o: GraphQLInputType, n: GraphQLInputType, path: string): void {
    const a = getNamedType(o), b = getNamedType(n);
    if (v.kind === Kind.LIST) for (const x of v.values) literal(x, o, n, path);
    if (v.kind === Kind.ENUM && isEnumType(a) && isEnumType(b) && !b.getValue(v.value)) add("refused", `${a.name}.${v.value}`, path, "no longer exists");
    if (v.kind === Kind.OBJECT && isInputObjectType(a) && isInputObjectType(b)) {
      const after = b.getFields(), before = a.getFields();
      for (const f of v.fields) {
        const was = before[f.name.value], now = after[f.name.value];
        if (!now) add("refused", `${a.name}.${f.name.value}`, path, "no longer exists");
        else if (was) literal(f.value, was.type, now.type, path);
      }
      for (const f of Object.values(after)) if (isRequiredInputField(f) && !v.fields.some((x) => x.name.value === f.name)) add("refused", `${b.name}.${f.name}`, path, "is required and the app does not send it");
    }
  }

  function argument(node: ArgumentNode, o: GraphQLInputType, n: GraphQLInputType, hasDefault: boolean, at: string, path: string) {
    if (node.value.kind !== Kind.VARIABLE) return literal(node.value, o, n, path);
    const def = variables.get(node.value.name.value);
    const type = def && typeFromAST(next, def.type as never) as GraphQLInputType | undefined;
    if (!def || !type) return;                            // a missing type is reported with the variables
    const filled = hasDefault || (def.defaultValue && def.defaultValue.kind !== Kind.NULL);
    const target = isNonNullType(n) && !isNonNullType(type) && filled ? getNullableType(n) : n;
    if (!isTypeSubTypeOf(next, type, target)) add("refused", at, path, `takes ${n} now, the app sends ${print(def.type)}`);
  }

  function field(node: FieldNode, o: GraphQLNamedType, n: GraphQLNamedType, path: string) {
    const name = node.name.value;
    if (name.startsWith("__") || !(isObjectType(o) || isInterfaceType(o))) return;
    const was = o.getFields()[name];
    if (!was) return;
    const at = `${o.name}.${name}`, here = [path, node.alias?.value ?? name].filter(Boolean).join(".");
    const now = isObjectType(n) || isInterfaceType(n) ? n.getFields()[name] : undefined;
    if (!now) return add("refused", at, here, "no longer exists");
    for (const a of node.arguments ?? []) {
      const x = was.args.find((y) => y.name === a.name.value), y = now.args.find((z) => z.name === a.name.value);
      if (!y) add("refused", `${at}(${a.name.value})`, here, "is no longer accepted");
      else if (x) argument(a, x.type, y.type, y.defaultValue !== undefined, `${at}(${y.name})`, here);
    }
    for (const a of now.args) if (isRequiredArgument(a) && !node.arguments?.some((x) => x.name.value === a.name)) add("refused", `${at}(${a.name})`, here, "is required and the app does not send it");
    output(was.type, now.type, at, here);
    if (node.selectionSet) selection(node.selectionSet, getNamedType(was.type), getNamedType(now.type), here);
  }

  function selection(set: SelectionSetNode, o: GraphQLNamedType, n: GraphQLNamedType, path: string) {
    const splits = set.selections.some((s) => s.kind !== Kind.FIELD);
    if (splits && isAbstractType(o) && isAbstractType(n)) {
      const known = new Set(old.getPossibleTypes(o).map((t) => t.name));
      for (const t of next.getPossibleTypes(n)) if (!known.has(t.name)) add("may", `${n.name}.${t.name}`, path, "is a kind the app has never seen");
    }
    for (const s of set.selections) {
      if (s.kind === Kind.FIELD) { field(s, o, n, path); continue; }
      const part = s.kind === Kind.INLINE_FRAGMENT ? s : op.fragments.get(s.name.value);
      if (!part) continue;
      const name = part.typeCondition?.name.value;
      if (!name) { selection(part.selectionSet, o, n, path); continue; }
      const a = old.getType(name), b = next.getType(name);
      if (a && !b) add("refused", name, path, "no longer exists");
      if (a && b) selection(part.selectionSet, a, b, path);
    }
  }

  for (const [name, def] of variables) {
    const a = typeFromAST(old, def.type as never) as GraphQLInputType | undefined, b = typeFromAST(next, def.type as never) as GraphQLInputType | undefined;
    if (a && !b) add("refused", getNamedType(a).name, `$${name}`, "no longer exists");
    if (a && b) input(a, b, `$${name}`, new Set());
  }
  const kind = op.node.operation, a = old.getRootType(kind), b = next.getRootType(kind);
  if (a && b) selection(op.node.selectionSet, a, b, "");
  else if (a) add("refused", a.name, "", "no longer exists");
  if (errors.length && !breaks.some((x) => x.kind === "refused")) add("refused", a?.name ?? "schema", "", readable(errors[0]));
  return { breaks, passesValidation: !errors.length, invalidToday: "" };
}
