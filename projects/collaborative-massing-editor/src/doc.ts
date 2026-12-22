export const USES = ["office", "residential", "retail", "parking"] as const;
export type Use = (typeof USES)[number];
export type Fields = {
  pos: { x: number; y: number };
  size: { w: number; d: number };
  floors: number;
  use: Use;
  deleted: boolean;
};
export type Key = keyof Fields;
export const KEYS: Key[] = ["pos", "size", "floors", "use", "deleted"];
export type Stamp = { t: number; by: string };
export type Reg<T> = { v: T; s: Stamp };
export type Block = { [K in Key]?: Reg<Fields[K]> };
/** `base` is the stamp the editor was looking at when it made the change. */
export type Op = { id: string; key: Key; v: Fields[Key]; s: Stamp; base: Stamp | null };
export type Conflict = { id: string; key: Key; kept: Reg<Fields[Key]>; lost: Reg<Fields[Key]> };
export type Plain = Fields & { id: string };
export type Doc = { blocks: Map<string, Block>; clock: number; seen: Set<string> };

export const emptyDoc = (): Doc => ({ blocks: new Map(), clock: 0, seen: new Set() });

export const newer = (a: Stamp, b: Stamp): boolean => a.t > b.t || (a.t === b.t && a.by > b.by);
const same = (a: Stamp | null, b: Stamp): boolean => !!a && a.t === b.t && a.by === b.by;
export const opKey = (op: Op): string => `${op.id}/${op.key}/${op.s.t}/${op.s.by}`;

/** Last-writer-wins register per field: idempotent and order independent. */
export function apply(doc: Doc, op: Op): Conflict | null {
  doc.clock = Math.max(doc.clock, op.s.t);
  if (doc.seen.has(opKey(op))) return null;
  doc.seen.add(opKey(op));
  let block = doc.blocks.get(op.id);
  if (!block) doc.blocks.set(op.id, (block = {}));
  const cur = block[op.key] as Reg<Fields[Key]> | undefined;
  const next = { v: op.v, s: op.s };
  const wins = !cur || newer(op.s, cur.s);
  if (wins) (block as Record<Key, Reg<Fields[Key]>>)[op.key] = next;
  if (!cur || same(op.base, cur.s) || cur.s.by === op.s.by) return null;
  if (JSON.stringify(cur.v) === JSON.stringify(op.v)) return null;
  return { id: op.id, key: op.key, kept: wins ? next : cur, lost: wins ? cur : next };
}

export function makeOp<K extends Key>(doc: Doc, by: string, id: string, key: K, v: Fields[K]): Op {
  const base = doc.blocks.get(id)?.[key]?.s ?? null;
  return { id, key, v, s: { t: doc.clock + 1, by }, base };
}

export function live(doc: Doc): Plain[] {
  const out: Plain[] = [];
  for (const [id, b] of doc.blocks) {
    if (!b.pos || !b.size || !b.floors || !b.use || !b.deleted || b.deleted.v) continue;
    out.push({ id, pos: b.pos.v, size: b.size.v, floors: b.floors.v, use: b.use.v, deleted: false });
  }
  return out.sort((a, b) => a.id.localeCompare(b.id, "en", { numeric: true }));
}

/** FNV-1a over the visible model, so two copies can be compared at a glance. */
export function fingerprint(doc: Doc): string {
  let h = 0x811c9dc5;
  for (const c of JSON.stringify(live(doc))) h = Math.imul(h ^ c.charCodeAt(0), 0x01000193);
  return (h >>> 0).toString(16).padStart(8, "0");
}

export type Change = { id: string; kind: "added" | "removed" | "changed"; detail: string };

export const describe = (key: Key, v: Fields[Key]): string => {
  if (key === "pos") { const p = v as Fields["pos"]; return `position ${p.x}, ${p.y} m`; }
  if (key === "size") { const s = v as Fields["size"]; return `footprint ${s.w} x ${s.d} m`; }
  if (key === "floors") return `${v} floors`;
  if (key === "deleted") return v ? "deleted" : "kept";
  return String(v);
};

export function diff(before: Plain[], after: Plain[]): Change[] {
  const old = new Map(before.map((b) => [b.id, b]));
  const out: Change[] = [];
  for (const b of after) {
    const a = old.get(b.id);
    old.delete(b.id);
    if (!a) { out.push({ id: b.id, kind: "added", detail: `${b.floors} floors, ${b.use}` }); continue; }
    const parts = KEYS.filter((k) => k !== "deleted" && JSON.stringify(a[k]) !== JSON.stringify(b[k]))
      .map((k) => `${describe(k, a[k])} to ${describe(k, b[k])}`);
    if (parts.length) out.push({ id: b.id, kind: "changed", detail: parts.join("; ") });
  }
  for (const id of old.keys()) out.push({ id, kind: "removed", detail: "" });
  return out;
}

/** Restoring a version is ordinary edits, so it syncs and history is never rewritten. */
export function restoreOps(doc: Doc, by: string, version: Plain[]): Op[] {
  const ops: Op[] = [];
  const push = <K extends Key>(id: string, key: K, v: Fields[K]) => {
    const op = makeOp(doc, by, id, key, v);
    ops.push(op);
    apply(doc, op);
  };
  const extra = new Set(live(doc).map((b) => b.id));
  for (const b of version) {
    extra.delete(b.id);
    for (const k of KEYS) if (JSON.stringify(doc.blocks.get(b.id)?.[k]?.v) !== JSON.stringify(b[k])) push(b.id, k, b[k]);
  }
  for (const id of extra) push(id, "deleted", true);
  return ops;
}

const num = (v: unknown, lo: number, hi: number): boolean => typeof v === "number" && v >= lo && v <= hi;
const stamp = (s: unknown): boolean => {
  const x = s as Stamp;
  return !!x && Number.isSafeInteger(x.t) && x.t > 0 && typeof x.by === "string" && x.by.length <= 24;
};

export function validOp(o: unknown): o is Op {
  const op = o as Op;
  if (!op || typeof op.id !== "string" || !/^[\w -]{1,24}$/.test(op.id) || !stamp(op.s)) return false;
  if (op.base !== null && !stamp(op.base)) return false;
  const v = op.v as never as Record<string, unknown>;
  switch (op.key) {
    case "pos": return !!v && num(v.x, -500, 500) && num(v.y, -500, 500);
    case "size": return !!v && num(v.w, 4, 100) && num(v.d, 4, 100);
    case "floors": return Number.isInteger(op.v) && num(op.v, 1, 60);
    case "use": return USES.includes(op.v as Use);
    case "deleted": return typeof op.v === "boolean";
    default: return false;
  }
}

export function seedOps(): Op[] {
  const rows: [string, number, number, number, number, number, Use][] = [
    ["Tower A", -34, -14, 24, 24, 12, "office"],
    ["Tower B", 30, -10, 22, 26, 9, "residential"],
    ["Podium", -4, 18, 46, 20, 2, "retail"],
    ["Garage", 36, 24, 26, 18, 4, "parking"],
    ["Loft", -40, 24, 20, 16, 5, "residential"],
  ];
  return rows.flatMap(([id, x, y, w, d, floors, use]) => {
    const v: Fields = { pos: { x, y }, size: { w, d }, floors, use, deleted: false };
    return KEYS.map((key): Op => ({ id, key, v: v[key], s: { t: 1, by: "seed" }, base: null }));
  });
}
