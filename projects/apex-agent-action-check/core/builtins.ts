import { addDays } from './soql';
import { NULL, Thrown, bool, int, isNull, isPrim, keyOf, list, mergeSources, prim, show, str, type ListV, type MapV, type Prim, type SetV, type Source, type Val } from './values';

type Args = Val[];
export const MAX_TEXT = 6_000_000;

const npe = () => new Thrown('NullPointerException', 'Attempt to de-reference a null object');
export const text = (v: Val): string => {
  if (isNull(v)) throw npe();
  return show(v);
};
export const num = (v: Val): number => {
  if (isNull(v)) throw npe();
  if (v.k !== 'integer' && v.k !== 'decimal') throw new Thrown('TypeException', `Expected a number, got ${v.k}`);
  return v.v as number;
};
const isBlank = (v: Val) => isNull(v) || show(v).trim() === '';
const sized = (s: string) => {
  if (s.length > MAX_TEXT) throw new Thrown('LimitException', 'Apex heap size too large');
  return s;
};
const at = (l: ListV, v: Val) => {
  const i = num(v);
  if (i < 0 || i >= l.items.length) throw new Thrown('ListException', `List index out of bounds: ${i}`);
  return i;
};
const escapeQuotes = (s: string) => s.replace(/[\\'"]/g, '\\$&');
const slice = (s: string, from: number, to = s.length) => {
  if (from < 0 || to > s.length || from > to) throw new Thrown('StringException', `Starting position out of bounds: ${from}`);
  return s.slice(from, to);
};
const group = (n: number, digits = 3) => n.toLocaleString('en-US', { maximumFractionDigits: digits });
const roundTo = (n: number, scale: number) => {
  const r = Number(`${Math.round(Number(`${Math.abs(n)}e${scale}`))}e-${scale}`);
  return n < 0 ? -r : r;
};
const regex = (s: string, flags = 'g') => {
  try { return new RegExp(s, flags); } catch { throw new Thrown('StringException', `Invalid regex: ${s}`); }
};

/** Methods on a String or Id. Null arguments to a comparison answer false, as in Apex. */
export const STRING: Record<string, (s: string, a: Args) => string | number | boolean | string[]> = {
  length: (s) => s.length,
  touppercase: (s) => s.toUpperCase(),
  tolowercase: (s) => s.toLowerCase(),
  trim: (s) => s.trim(),
  tostring: (s) => s,
  capitalize: (s) => s.charAt(0).toUpperCase() + s.slice(1),
  normalizespace: (s) => s.trim().replace(/\s+/g, ' '),
  contains: (s, [x]) => s.includes(text(x)),
  containsignorecase: (s, [x]) => s.toLowerCase().includes(text(x).toLowerCase()),
  startswith: (s, [x]) => s.startsWith(text(x)),
  startswithignorecase: (s, [x]) => s.toLowerCase().startsWith(text(x).toLowerCase()),
  endswith: (s, [x]) => s.endsWith(text(x)),
  equals: (s, [x]) => !isNull(x) && s === show(x),
  equalsignorecase: (s, [x]) => !isNull(x) && s.toLowerCase() === show(x).toLowerCase(),
  indexof: (s, [x]) => s.indexOf(text(x)),
  left: (s, [n]) => s.slice(0, Math.max(0, num(n))),
  right: (s, [n]) => (num(n) <= 0 ? '' : s.slice(-num(n))),
  substring: (s, [a, b]) => slice(s, num(a), b && num(b)),
  substringafter: (s, [x]) => (s.includes(text(x)) ? s.slice(s.indexOf(text(x)) + text(x).length) : ''),
  substringbefore: (s, [x]) => (s.includes(text(x)) ? s.slice(0, s.indexOf(text(x))) : s),
  replace: (s, [a, b]) => s.split(text(a)).join(text(b)),
  replaceall: (s, [a, b]) => s.replace(regex(text(a)), text(b)),
  remove: (s, [a]) => s.split(text(a)).join(''),
  matches: (s, [a]) => regex(`^(?:${text(a)})$`, '').test(s),
  split: (s, [a]) => s.split(regex(text(a))),
  isnumeric: (s) => /^\d+$/.test(s),
  isalphanumeric: (s) => /^[a-z0-9]+$/i.test(s),
  leftpad: (s, [n, p]) => s.padStart(Math.min(num(n), MAX_TEXT), p ? text(p) : ' '),
  rightpad: (s, [n, p]) => s.padEnd(Math.min(num(n), MAX_TEXT), p ? text(p) : ' '),
  abbreviate: (s, [n]) => (s.length > num(n) ? `${s.slice(0, Math.max(0, num(n) - 3))}...` : s),
};

const wrap = (r: string | number | boolean | string[], src: readonly Source[]): Val => {
  if (typeof r === 'string') return str(sized(r), src);
  if (typeof r === 'number') return int(r, src);
  if (typeof r === 'boolean') return bool(r, src);
  return list(r.map((x) => str(x, src)), { name: 'string', label: 'String', args: [] });
};

const NUMBER: Record<string, (n: number, a: Args) => Val> = {
  format: (n) => str(group(n)),
  intvalue: (n) => int(Math.trunc(n)),
  longvalue: (n) => int(Math.trunc(n)),
  doublevalue: (n) => prim('decimal', n),
  setscale: (n, [s]) => prim('decimal', roundTo(n, num(s))),
  round: (n) => int(roundTo(n, 0)),
  toplainstring: (n) => str(String(n)),
};
const DATE: Record<string, (d: string, a: Args) => Val> = {
  adddays: (d, [n]) => prim('date', addDays(d, num(n))),
  daysbetween: (d, [e]) => int((Date.parse(text(e).slice(0, 10)) - Date.parse(d)) / 86_400_000),
  year: (d) => int(Number(d.slice(0, 4))),
  month: (d) => int(Number(d.slice(5, 7))),
  day: (d) => int(Number(d.slice(8, 10))),
  format: (d) => str(`${Number(d.slice(5, 7))}/${Number(d.slice(8, 10))}/${d.slice(0, 4)}`),
};

/** What a count or a key check gives away: which records are in the collection. */
const heldBy = (items: Iterable<Val>): readonly Source[] => {
  const out: Source[] = [];
  for (const v of items) {
    const first = v.k === 'record' ? v.fields.get('id') ?? v.fields.values().next().value : v;
    if (first && isPrim(first) && first.src.length) out.push(first.src[0]);
  }
  return out;
};
const pairs = (m: MapV) => [...m.items.values()].map(([k, v]) => (isPrim(k) && k.src.length ? k : v));

const LIST: Record<string, (l: ListV, a: Args) => Val> = {
  add: (l, a) => { if (a.length > 1) l.items.splice(num(a[0]), 0, a[1]); else l.items.push(a[0]); return NULL; },
  addall: (l, [o]) => { l.items.push(...each(o)); return NULL; },
  size: (l) => int(l.items.length, heldBy(l.items)),
  isempty: (l) => bool(!l.items.length, heldBy(l.items)),
  get: (l, [i]) => l.items[at(l, i)],
  set: (l, [i, v]) => { l.items[at(l, i)] = v; return NULL; },
  remove: (l, [i]) => l.items.splice(at(l, i), 1)[0],
  clear: (l) => { l.items = []; return NULL; },
  contains: (l, [v]) => { const hit = l.items.filter((x) => keyOf(x) === keyOf(v)); return bool(hit.length > 0, heldBy(hit)); },
  indexof: (l, [v]) => int(l.items.findIndex((x) => keyOf(x) === keyOf(v))),
  clone: (l) => ({ ...l, items: [...l.items], fromQuery: undefined }),
  iterator: () => { throw new Thrown('TypeException', 'Iterators are not run by this checker.'); },
  sort: (l) => {
    l.items.sort((a, b) => {
      const x = isPrim(a) ? a.v : keyOf(a), y = isPrim(b) ? b.v : keyOf(b);
      return x === y ? 0 : x === null ? -1 : y === null ? 1 : x < y ? -1 : 1;
    });
    return NULL;
  },
};
const SET: Record<string, (s: SetV, a: Args) => Val> = {
  add: (s, [v]) => { const had = s.items.has(keyOf(v)); if (!had) s.items.set(keyOf(v), v); return bool(!had); },
  addall: (s, [o]) => { const n = s.items.size; for (const v of each(o)) s.items.set(keyOf(v), v); return bool(s.items.size > n); },
  contains: (s, [v]) => { const hit = s.items.get(keyOf(v)); return bool(!!hit, hit && heldBy([hit])); },
  containsall: (s, [o]) => bool(each(o).every((v) => s.items.has(keyOf(v)))),
  remove: (s, [v]) => bool(s.items.delete(keyOf(v))),
  removeall: (s, [o]) => { for (const v of each(o)) s.items.delete(keyOf(v)); return NULL; },
  retainall: (s, [o]) => { const keep = new Set(each(o).map(keyOf)); for (const k of [...s.items.keys()]) if (!keep.has(k)) s.items.delete(k); return NULL; },
  size: (s) => int(s.items.size, heldBy(s.items.values())),
  isempty: (s) => bool(!s.items.size, heldBy(s.items.values())),
  clear: (s) => { s.items.clear(); return NULL; },
  clone: (s) => ({ ...s, items: new Map(s.items) }),
};
const MAP: Record<string, (m: MapV, a: Args) => Val> = {
  put: (m, [k, v]) => { const old = m.items.get(keyOf(k)); m.items.set(keyOf(k), [k, v]); return old?.[1] ?? NULL; },
  putall: (m, [o]) => { fillMap(m, o); return NULL; },
  get: (m, [k]) => m.items.get(keyOf(k))?.[1] ?? NULL,
  containskey: (m, [k]) => { const hit = m.items.get(keyOf(k)); return bool(!!hit, hit && heldBy(isPrim(hit[0]) && hit[0].src.length ? [hit[0]] : [hit[1]])); },
  remove: (m, [k]) => { const old = m.items.get(keyOf(k)); m.items.delete(keyOf(k)); return old?.[1] ?? NULL; },
  keyset: (m) => ({ k: 'set', items: new Map([...m.items].map(([k, e]) => [k, e[0]])) }),
  values: (m) => list([...m.items.values()].map((e) => e[1]), m.types?.[1]),
  size: (m) => int(m.items.size, heldBy(pairs(m))),
  isempty: (m) => bool(!m.items.size, heldBy(pairs(m))),
  clear: (m) => { m.items.clear(); return NULL; },
  clone: (m) => ({ ...m, items: new Map(m.items) }),
};

export function each(v: Val): Val[] {
  if (isNull(v)) throw npe();
  if (v.k === 'list') return [...v.items];
  if (v.k === 'set') return [...v.items.values()];
  throw new Thrown('TypeException', `Cannot loop over ${v.k}`);
}

export function fillMap(m: MapV, from: Val) {
  if (from.k === 'map') { for (const [k, e] of from.items) m.items.set(k, e); return; }
  for (const r of each(from)) {
    if (r.k !== 'record') throw new Thrown('TypeException', 'A map can be built from records or from another map.');
    const id = r.fields.get('id');
    if (!id || isNull(id)) throw new Thrown('ListException', 'A record without an Id cannot be a map key.');
    m.items.set(keyOf(id), [id, r]);
  }
}

/** True when some value kind has a method of this name; anything else is refused before the first run. */
const KNOWN = new Set([STRING, NUMBER, DATE, LIST, SET, MAP].flatMap(Object.keys));
export const knownMethod = (name: string) => KNOWN.has(name);

/** Null-safe keys: `Object.hasOwn` keeps names such as "constructor" out. */
const pick = <T>(table: Record<string, T>, name: string) => (Object.hasOwn(table, name) ? table[name] : undefined);

export function callMethod(self: Val, name: string, args: Args): Val | undefined {
  if (isNull(self)) throw npe();
  const src = isPrim(self) ? mergeSources(self, ...args.filter(isPrim)) : [];
  switch (self.k) {
    case 'string': case 'id': { const f = pick(STRING, name); return f && wrap(f(self.v as string, args), src); }
    case 'integer': case 'decimal': { const f = pick(NUMBER, name); const r = f?.(self.v as number, args); return r && isPrim(r) ? { ...r, src } : r; }
    case 'date': { const f = pick(DATE, name); const r = f?.(self.v as string, args); return r && isPrim(r) ? { ...r, src } : r; }
    case 'list': return pick(LIST, name)?.(self, args);
    case 'set': return pick(SET, name)?.(self, args);
    case 'map': return pick(MAP, name)?.(self, args);
    default: return undefined;
  }
}

export const STATIC: Record<string, (a: Args, today: string) => Val> = {
  'string.valueof': ([v]) => (isNull(v) ? v : str(sized(show(v)), mergeSources(v))),
  'string.isblank': ([v]) => bool(isBlank(v), mergeSources(v)),
  'string.isnotblank': ([v]) => bool(!isBlank(v), mergeSources(v)),
  'string.isempty': ([v]) => bool(isNull(v) || show(v) === '', mergeSources(v)),
  'string.isnotempty': ([v]) => bool(!isNull(v) && show(v) !== '', mergeSources(v)),
  'string.escapesinglequotes': ([v]) => str(escapeQuotes(text(v)), mergeSources(v)),
  'string.join': ([l, sep]) => str(sized(each(l).map(show).join(text(sep))), mergeSources(l)),
  'string.format': ([t, l]) => str(sized(text(t).replace(/\{(\d+)\}/g, (m, i) => (each(l)[i] ? show(each(l)[i]) : m)).replace(/''/g, "'")), mergeSources(t, l)),
  'integer.valueof': ([v]) => whole(v),
  'long.valueof': ([v]) => whole(v),
  'decimal.valueof': ([v]) => decimal(v),
  'double.valueof': ([v]) => decimal(v),
  'id.valueof': ([v]) => toId(v),
  'date.today': (_a, today) => prim('date', today),
  'system.today': (_a, today) => prim('date', today),
  'datetime.now': (_a, today) => prim('datetime', Date.parse(`${today}T15:00:00Z`)),
  'system.now': (_a, today) => prim('datetime', Date.parse(`${today}T15:00:00Z`)),
  'date.valueof': ([v]) => {
    const m = /^(\d{4})-(\d\d?)-(\d\d?)/.exec(text(v));
    if (!m) throw new Thrown('TypeException', `Invalid date: ${show(v)}`);
    return prim('date', `${m[1]}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}`, mergeSources(v));
  },
  'date.newinstance': ([y, m, d]) => prim('date', addDays(`${num(y)}-${String(num(m)).padStart(2, '0')}-01`, num(d) - 1), mergeSources(y, m, d)),
  'math.max': ([a, b]) => (num(a) >= num(b) ? a : b),
  'math.min': ([a, b]) => (num(a) <= num(b) ? a : b),
  'math.abs': ([a]) => ({ ...(a as Prim), v: Math.abs(num(a)) }),
  'system.debug': () => NULL,
  'userinfo.getuserid': () => prim('id', '005AG0000000001AAA'),
};

function whole(v: Val): Val {
  const t = text(v).trim();
  if (!/^-?\d+(\.\d+)?$/.test(t)) throw new Thrown('TypeException', `Invalid integer: ${t}`);
  return int(Math.trunc(Number(t)), mergeSources(v));
}
function decimal(v: Val): Val {
  const t = text(v).trim();
  if (!/^-?\d*\.?\d+$/.test(t)) throw new Thrown('TypeException', `Invalid decimal: ${t}`);
  return prim('decimal', Number(t), mergeSources(v));
}
export function toId(v: Val): Val {
  if (isNull(v) || v.k === 'id') return v;
  const t = show(v);
  if (!/^[A-Za-z0-9]{15}([A-Za-z0-9]{3})?$/.test(t)) throw new Thrown('StringException', `Invalid id: ${t}`);
  return prim('id', t, mergeSources(v));
}
