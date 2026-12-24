import { DECK_EYE, FRONT_EYE, ROW_DEPTH, ROW_RISE, SEAT_PITCH, SPACE_DEPTH, SPACE_WIDTH, SEATED_EYE, bottom, deckGrid, facing, inside, overlaps, right, seatGrid } from "./rules";
import type { Item, Rect } from "./types";

export interface View { id: string; name: string; kind: "stand" | "wheelchair"; installed: number; clear: number; blocked: { x: number; y: number }[] }

interface Eyes { n: number; x: Float64Array; y: Float64Array; z: Float64Array }

/** The field centre and the points halfway to each end of its long side. */
export function targets(f: Rect): [number, number][] {
  const cx = f.x + f.w / 2, cy = f.y + f.d / 2;
  return f.w >= f.d ? [[cx, cy], [cx - f.w / 4, cy], [cx + f.w / 4, cy]] : [[cx, cy], [cx, cy - f.d / 4], [cx, cy + f.d / 4]];
}

const place = (r: Rect) => `${r.x},${r.y},${r.w},${r.d}`;

/** Small bounded cache: trying hundreds of positions asks the same question about the same stand again and again. */
class Cache<T> {
  private map = new Map<string, T>();
  private size = 0;
  constructor(private limit: number, private weigh: (v: T) => number) {}
  get(key: string, make: () => T): T {
    const known = this.map.get(key);
    if (known !== undefined) return known;
    const v = make();
    this.size += this.weigh(v);
    if (this.size > this.limit) { this.map.clear(); this.size = this.weigh(v); }
    this.map.set(key, v);
    return v;
  }
}

const eyesCache = new Cache<Eyes>(8e6, (e) => e.n * 24);
const maskCache = new Cache<Uint8Array>(24e6, (m) => m.length);

function eyes(i: Item, field: Rect): Eyes {
  return eyesCache.get(`${i.kind}|${place(i)}|${i.h}|${place(field)}`, () => {
    const face = facing(i, field);
    const deck = i.kind === "wheelchair";
    const { rows, per } = deck ? deckGrid(i, face) : seatGrid(i, face);
    const [step, depth] = deck ? [SPACE_WIDTH, SPACE_DEPTH] : [SEAT_PITCH, ROW_DEPTH];
    const n = rows * per;
    const e: Eyes = { n, x: new Float64Array(n), y: new Float64Array(n), z: new Float64Array(n) };
    for (let r = 0, k = 0; r < rows; r++) {
      const back = (r + 0.5) * depth;
      for (let c = 0; c < per; c++, k++) {
        const along = (c + 0.5) * step;
        if (face === "S") { e.x[k] = i.x + along; e.y[k] = bottom(i) - back; }
        else if (face === "N") { e.x[k] = i.x + along; e.y[k] = i.y + back; }
        else if (face === "E") { e.x[k] = right(i) - back; e.y[k] = i.y + along; }
        else { e.x[k] = i.x + back; e.y[k] = i.y + along; }
        e.z[k] = deck ? i.h + DECK_EYE : FRONT_EYE + r * ROW_RISE;
      }
    }
    return e;
  });
}

/** Does the line from an eye down to a point on the ground pass through a box of height h? */
export function crosses(ex: number, ey: number, ez: number, tx: number, ty: number, box: Rect, h: number): boolean {
  let t0 = 0, t1 = 1;
  for (const [p, q, lo, hi] of [[ex, tx, box.x, right(box)], [ey, ty, box.y, bottom(box)]]) {
    const v = q - p;
    if (Math.abs(v) < 1e-9) {
      if (p <= lo || p >= hi) return false;
      continue;
    }
    const a = (lo - p) / v, b = (hi - p) / v;
    t0 = Math.max(t0, Math.min(a, b));
    t1 = Math.min(t1, Math.max(a, b));
    if (t0 >= t1) return false;
  }
  return ez * (1 - t1) < h;
}

function mask(i: Item, box: Item, field: Rect): Uint8Array {
  return maskCache.get(`${i.kind}|${place(i)}|${i.h}|${place(field)}|${place(box)}|${box.h}`, () => {
    const e = eyes(i, field);
    const pts = targets(field);
    const m = new Uint8Array(e.n);
    for (let k = 0; k < e.n; k++) if (pts.some(([tx, ty]) => crosses(e.x[k], e.y[k], e.z[k], tx, ty, box, box.h))) m[k] = 1;
    return m;
  });
}

/** A camera platform on a stand is built up from the highest row under it. */
export function topOf(box: Item, items: Item[], field: Rect): number {
  if (box.kind !== "camera") return box.h;
  let floor = 0;
  for (const s of items) if (s.kind === "stand" && overlaps(s, box)) {
    const face = facing(s, field);
    const deep = face === "S" ? bottom(s) - box.y : face === "N" ? bottom(box) - s.y : face === "E" ? right(s) - box.x : right(box) - s.x;
    const row = Math.min(Math.ceil(deep / ROW_DEPTH - 1e-6), seatGrid(s, face).rows) - 1;
    floor = Math.max(floor, FRONT_EYE - SEATED_EYE + row * ROW_RISE);
  }
  return floor + box.h;
}

const BLOCKERS = new Set(["camera", "tent", "structure", "vehicle", "generator", "building"]);

export function readViews(items: Item[], field: Item): View[] {
  const boxes = items.filter((i) => BLOCKERS.has(i.kind) && i.h > 0).map((i) => ({ ...i, h: topOf(i, items, field) }));
  return items.filter((i) => i.kind === "stand" || i.kind === "wheelchair").map((i) => {
    const e = eyes(i, field);
    const x = Math.min(i.x, field.x), y = Math.min(i.y, field.y);
    const reach: Rect = { x, y, w: Math.max(right(i), right(field)) - x, d: Math.max(bottom(i), bottom(field)) - y };
    const masks = boxes.filter((b) => overlaps(b, reach)).map((b) => mask(i, b, field));
    const covers = i.kind === "stand" ? items.filter((o) => (o.kind === "camera" || o.kind === "wheelchair") && overlaps(o, i)) : [];
    const v: View = { id: i.id, name: i.name, kind: i.kind as View["kind"], installed: 0, clear: 0, blocked: [] };
    for (let k = 0; k < e.n; k++) {
      if (covers.some((c) => inside(e.x[k], e.y[k], c))) continue;
      v.installed++;
      if (masks.some((m) => m[k])) v.blocked.push({ x: e.x[k], y: e.y[k] });
      else v.clear++;
    }
    return v;
  });
}
