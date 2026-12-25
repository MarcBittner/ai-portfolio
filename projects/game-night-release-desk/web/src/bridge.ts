import {
  type ConstDirectiveNode, type DefinitionNode, type FieldDefinitionNode, type InputValueDefinitionNode, type TypeNode,
  Kind, parse, print,
} from "graphql";

type Def = DefinitionNode & { name?: { value: string } };
type Fields = { fields?: FieldDefinitionNode[]; interfaces?: { name: { value: string } }[] };
type Any = Record<string, any>;
export type Built = { sdl: string; renamed: Record<string, string>; notes: Record<string, string> };

const named = (t: TypeNode): string => (t.kind === Kind.NAMED_TYPE ? t.name.value : named(t.type));
const clone = <T>(x: T): T => JSON.parse(JSON.stringify(x));
const word = (value: string) => ({ kind: Kind.NAME as const, value });
const swap = (t: TypeNode, to: string): TypeNode => (t.kind === Kind.NAMED_TYPE ? { ...t, name: word(to) } : { ...t, type: swap(t.type, to) } as TypeNode);
const deprecated = (reason: string): ConstDirectiveNode => ({
  kind: Kind.DIRECTIVE, name: word("deprecated"),
  arguments: [{ kind: Kind.ARGUMENT, name: word("reason"), value: { kind: Kind.STRING, value: reason } }],
});
const mark = <T extends { directives?: readonly ConstDirectiveNode[] }>(n: T, reason: string): T => ({
  ...n, directives: [...(n.directives ?? []).filter((d) => d.name.value !== "deprecated"), deprecated(reason)],
});

/**
 * Writes the schema that ships: `next`, but with every change in `hold` as it was, and every change in `bridge`
 * in both forms. The old form keeps its name, because installed apps cannot learn a new one.
 */
export function buildBridge(oldText: string, nextText: string, bridge: string[], hold: string[]): Built {
  const load = (text: string) => {
    const map = new Map<string, Any>(), rest: DefinitionNode[] = [];
    for (const d of clone(parse(text, { noLocation: true })).definitions as Def[]) d.name && !d.kind.endsWith("Extension") ? map.set(d.name.value, d as Any) : rest.push(d);
    return { map, rest };
  };
  const old = load(oldText).map, { map: cur, rest } = load(nextText);
  const renamed: Record<string, string> = {}, notes: Record<string, string> = {};

  /** Bring back every type that a restored member needs. */
  function need(name: string) {
    const def = old.get(name);
    if (cur.has(name) || !def) return;
    cur.set(name, clone(def));
    for (const f of def.fields ?? []) { need(named(f.type)); for (const a of f.arguments ?? []) need(named(a.type)); }
    for (const t of def.types ?? []) need(t.name.value);
  }
  const free = (has: (n: string) => boolean, name: string) => { let i = 2; while (has(`${name}V${i}`)) i++; return `${name}V${i}`; };
  const put = <T extends { name: { value: string } }>(list: T[], item: T) => {
    const at = list.findIndex((x) => x.name.value === item.name.value);
    if (at < 0) list.push(item); else list[at] = item;
  };
  const get = (list: Any[] | undefined, name: string) => list?.find((x) => x.name.value === name);

  function member(type: string, name: string, keepNew: boolean) {
    const def = cur.get(type) as (Any & Fields) | undefined, was = get(old.get(type)?.fields, name) as FieldDefinitionNode | undefined;
    if (!def) { need(type); return; }
    const fields = (def.fields ??= []) as FieldDefinitionNode[], now = get(fields, name) as FieldDefinitionNode | undefined;
    if (!was) { if (!keepNew) def.fields = fields.filter((f) => f.name.value !== name); return; }
    need(named(was.type));
    for (const a of was.arguments ?? []) need(named(a.type));
    if (!now) put(fields, keepNew ? mark(clone(was), "Installed apps still ask for this.") : clone(was));
    else if (keepNew) {
      const v2 = free((n) => !!get(fields, n), name);
      renamed[`${type}.${name}`] = v2;
      put(fields, mark(clone(was), `Use ${v2}.`));
      fields.push({ ...clone(now), name: word(v2) });
    } else put(fields, clone(was));
    if (def.kind === Kind.INTERFACE_TYPE_DEFINITION) for (const [n, d] of cur) if (d.kind === Kind.OBJECT_TYPE_DEFINITION && d.interfaces?.some((i: Any) => i.name.value === type)) member(n, name, keepNew);
    notes[`${type}.${name}`] = !now ? "keep serving the old field"
      : `serve the old field and the new one, ${renamed[`${type}.${name}`] ?? name}${was.type.kind === Kind.NON_NULL_TYPE && now.type.kind !== Kind.NON_NULL_TYPE ? "; old apps need a value each time, so put a stand-in in the old field when there is none" : ""}`;
  }

  function argument(type: string, name: string, arg: string, keepNew: boolean) {
    const f = get(cur.get(type)?.fields, name), was = get(get(old.get(type)?.fields, name)?.arguments, arg);
    if (!f) return;
    const args = (f.arguments ??= []) as InputValueDefinitionNode[], now = get(args, arg) as InputValueDefinitionNode | undefined;
    if (was) { need(named(was.type)); put(args, clone(was) as InputValueDefinitionNode); notes[`${type}.${name}(${arg})`] = "accept it as before"; }
    else if (!keepNew) f.arguments = args.filter((a) => a.name.value !== arg);
    else if (now?.type.kind === Kind.NON_NULL_TYPE) { put(args, { ...now, type: now.type.type }); notes[`${type}.${name}(${arg})`] = "make it optional, and handle a request without it"; }
  }

  /** A new enum value or union member: old fields keep the old set, new fields get the new one. */
  function choice(type: string, value: string, key: "values" | "types", keepNew: boolean) {
    const def = cur.get(type)!, had = get(old.get(type)?.[key], value);
    if (had) { if (!get(def[key], value)) def[key].push(clone(had)); notes[`${type}.${value}`] = "keep accepting it"; return; }
    if (keepNew) {
      const twin = renamed[type] ?? free((n) => cur.has(n), type);
      if (!renamed[type]) {
        renamed[type] = twin;
        cur.set(twin, { ...clone(def), name: word(twin) });
        for (const [n, d] of cur) {
          if (d.kind !== Kind.OBJECT_TYPE_DEFINITION && d.kind !== Kind.INTERFACE_TYPE_DEFINITION) continue;
          for (const f of [...(d.fields ?? [])] as FieldDefinitionNode[]) {
            if (named(f.type) !== type) continue;
            const v2 = free((x) => !!get(d.fields, x), f.name.value);
            renamed[`${n}.${f.name.value}`] = v2;
            put(d.fields, mark(f, `Use ${v2}.`));
            d.fields.push({ ...clone(f), name: word(v2), type: swap(f.type, twin), directives: [] });
          }
        }
      }
      renamed[`${type}.${value}`] = twin;
      notes[`${type}.${value}`] = `send it only in fields of type ${twin}; send an old value in fields of type ${type}`;
    }
    def[key] = def[key].filter((v: Any) => v.name.value !== value);
  }

  function apply(at: string, keepNew: boolean) {
    const m = /^(\w+)(?:\.(\w+)(?:\((\w+)\))?)?$/.exec(at);
    if (!m) return;
    const [, type = "", name, arg] = m;
    if (!name) {
      if (old.has(type)) { if (!keepNew || !cur.has(type)) { cur.delete(type); need(type); } } else if (!keepNew) cur.delete(type);
      return;
    }
    if (arg) return argument(type, name, arg, keepNew);
    const kind = (cur.get(type) ?? old.get(type))?.kind;
    if (kind === Kind.ENUM_TYPE_DEFINITION && cur.has(type)) return choice(type, name, "values", keepNew);
    if (kind === Kind.UNION_TYPE_DEFINITION && cur.has(type)) return choice(type, name, "types", keepNew);
    if (kind === Kind.INPUT_OBJECT_TYPE_DEFINITION && cur.has(type)) {
      const list = cur.get(type)!.fields as InputValueDefinitionNode[], was = get(old.get(type)?.fields, name), now = get(list, name);
      if (was) { need(named(was.type)); put(list, clone(was) as InputValueDefinitionNode); notes[at] = "accept it as before"; }
      else if (!keepNew) cur.get(type)!.fields = list.filter((f) => f.name.value !== name);
      else if (now?.type.kind === Kind.NON_NULL_TYPE) { put(list, { ...now, type: now.type.type } as InputValueDefinitionNode); notes[at] = "make it optional, and handle a request without it"; }
      return;
    }
    member(type, name, keepNew);
  }

  for (const at of hold) apply(at, false);
  for (const at of bridge) apply(at, true);
  return { sdl: print({ kind: Kind.DOCUMENT, definitions: [...rest, ...cur.values()] as DefinitionNode[] }) + "\n", renamed, notes };
}
