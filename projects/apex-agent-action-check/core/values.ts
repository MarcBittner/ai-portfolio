/** One field of one record, as read by one query. Values carry these so an answer can be traced back. */
export interface Source { object: string; id: string; field: string; line: number }

export interface Type { name: string; label: string; args: Type[] }

export type Val = Prim | ListV | SetV | MapV | Rec | Inst | Token;
export type PrimKind = 'null' | 'string' | 'id' | 'integer' | 'decimal' | 'boolean' | 'date' | 'datetime';
export interface Prim { k: PrimKind; v: string | number | boolean | null; src: readonly Source[] }
export interface ListV { k: 'list'; items: Val[]; type?: Type; fromQuery?: string }
export interface SetV { k: 'set'; items: Map<string, Val>; type?: Type }
export interface MapV { k: 'map'; items: Map<string, [Val, Val]>; types?: [Type, Type] }
/** `queried` is set for a record that came from a query: reading any other field then throws, as in Apex. */
export interface Rec { k: 'record'; object: string; fields: Map<string, Val>; queried?: Set<string>; dirty?: Set<string>; children: Map<string, ListV> }
export interface Inst { k: 'object'; cls: string; label: string; fields: Map<string, Val>; uid: number }
/** Constants and describe results: AccessLevel.USER_MODE, enum values, field describes. */
export interface Token { k: 'token'; what: string; name: string; data?: unknown }

const NONE: readonly Source[] = [];
export const prim = (k: PrimKind, v: Prim['v'], src: readonly Source[] = NONE): Prim => ({ k, v, src });
export const NULL = prim('null', null);
export const str = (v: string, src?: readonly Source[]) => prim('string', v, src);
export const int = (v: number, src?: readonly Source[]) => prim('integer', v, src);
export const bool = (v: boolean, src?: readonly Source[]) => prim('boolean', v, src);
export const list = (items: Val[], type?: Type): ListV => ({ k: 'list', items, type });

export const isNull = (v: Val) => v.k === 'null';
export const isPrim = (v: Val): v is Prim => 'src' in v;

export function mergeSources(...vals: Val[]): readonly Source[] {
  let out: Source[] | undefined;
  let first: readonly Source[] = NONE;
  for (const v of vals) {
    const src = sourcesOf(v);
    if (!src.length) continue;
    if (!first.length) { first = src; continue; }
    out ??= [...first];
    for (const s of src) if (!out.includes(s)) out.push(s);
  }
  return out ?? first;
}

export function sourcesOf(v: Val, seen = new Set<Val>()): readonly Source[] {
  if (isPrim(v)) return v.src;
  if (seen.has(v)) return NONE;
  seen.add(v);
  const out = new Set<Source>();
  for (const child of childrenOf(v)) for (const s of sourcesOf(child, seen)) out.add(s);
  return [...out];
}

function childrenOf(v: Val): Val[] {
  switch (v.k) {
    case 'list': return v.items;
    case 'set': return [...v.items.values()];
    case 'map': return [...v.items.values()].flat();
    case 'record': return [...v.fields.values(), ...v.children.values()];
    case 'object': return [...v.fields.values()];
    default: return [];
  }
}

export function keyOf(v: Val): string {
  switch (v.k) {
    case 'null': return 'null';
    case 'string': case 'id': return `s:${v.v}`;
    case 'integer': case 'decimal': return `n:${v.v}`;
    case 'boolean': case 'date': case 'datetime': return `${v.k}:${v.v}`;
    case 'list': return `[${v.items.map(keyOf).join()}]`;
    case 'set': return `{${[...v.items.keys()].join()}}`;
    case 'map': return `{${[...v.items].map(([k, e]) => `${k}=${keyOf(e[1])}`).join()}}`;
    case 'record': return `${v.object}(${[...v.fields].map(([k, e]) => `${k}=${keyOf(e)}`).sort().join()})`;
    case 'object': return `#${v.uid}`;
    case 'token': return `${v.what}.${v.name}`;
  }
}

export function show(v: Val): string {
  switch (v.k) {
    case 'null': return 'null';
    case 'list': return `(${v.items.map(show).join(', ')})`;
    case 'set': return `{${[...v.items.values()].map(show).join(', ')}}`;
    case 'map': return `{${[...v.items.values()].map(([k, e]) => `${show(k)}=${show(e)}`).join(', ')}}`;
    case 'record': return `${v.object}:{${[...v.fields].map(([k, e]) => `${k}=${show(e)}`).join(', ')}}`;
    case 'object': return `${v.label}:[${[...v.fields].map(([k, e]) => `${k}=${show(e)}`).join(', ')}]`;
    case 'token': return v.name;
    case 'date': return `${v.v} 00:00:00`;
    case 'datetime': return new Date(v.v as number).toISOString().slice(0, 19).replace('T', ' ');
    default: return String(v.v);
  }
}

/** The text cannot be checked: it does not parse, does not compile, or uses something the checker does not run. */
export class CannotCheck extends Error {
  constructor(message: string, readonly line?: number) { super(message); }
}

/** An Apex exception on its way up. */
export class Thrown extends Error {
  constructor(readonly type: string, readonly text: string, public line?: number, readonly src: readonly Source[] = NONE) {
    super(`${type}: ${text}`);
  }
}
