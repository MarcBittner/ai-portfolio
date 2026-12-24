import type { Brief, Item, Rect, Use } from "./types";

export const SEAT_PITCH = 1.9;
export const ROW_DEPTH = 2.75;
export const FRONT_EYE = 5.5;
export const SEATED_EYE = 4;
export const ROW_RISE = 1.25;
export const SPACE_WIDTH = 5;
export const SPACE_DEPTH = 8;
export const DECK_EYE = 3.9;
export const TRUCK = 40;
export const MIN_OPENING = 4;

export const AREA_PER_PERSON: Record<Exclude<Use, "">, number> = { hospitality: 15, standing: 5, office: 150, kitchen: 200, storage: 300 };

const EPS = 1e-6;
export const right = (r: Rect) => r.x + r.w;
export const bottom = (r: Rect) => r.y + r.d;
export const area = (r: Rect) => r.w * r.d;
export const overlaps = (a: Rect, b: Rect) => a.x < right(b) - EPS && b.x < right(a) - EPS && a.y < bottom(b) - EPS && b.y < bottom(a) - EPS;
export const inside = (x: number, y: number, r: Rect) => x > r.x && x < right(r) && y > r.y && y < bottom(r);

export function gap(a: Rect, b: Rect): number {
  const dx = Math.max(a.x - right(b), b.x - right(a), 0);
  const dy = Math.max(a.y - bottom(b), b.y - bottom(a), 0);
  return Math.hypot(dx, dy);
}

export function between(a: Rect, b: Rect): Rect {
  const x = Math.min(right(a), right(b)), y = Math.min(bottom(a), bottom(b));
  const x2 = Math.max(a.x, b.x), y2 = Math.max(a.y, b.y);
  return { x: Math.min(x, x2), y: Math.min(y, y2), w: Math.abs(x2 - x), d: Math.abs(y2 - y) };
}

/** The parts of [from, to] that no block covers. */
function openParts(from: number, to: number, blocks: [number, number][]): [number, number][] {
  const out: [number, number][] = [];
  let at = from;
  for (const [a, b] of [...blocks].sort((p, q) => p[0] - q[0])) {
    if (a > at) out.push([at, Math.min(a, to)]);
    at = Math.max(at, b);
    if (at >= to) break;
  }
  if (at < to) out.push([at, to]);
  return out;
}

export interface LaneReading { width: number; pinch: Rect | null; by: Item[] }

/** A truck cannot side-step within its own length, so every truck length of lane is read as one straight piece. */
export function laneClear(lane: Rect, items: Item[]): LaneReading {
  const alongX = lane.w >= lane.d;
  const [from, to] = alongX ? [lane.x, right(lane)] : [lane.y, bottom(lane)];
  const [near, far] = alongX ? [lane.y, bottom(lane)] : [lane.x, right(lane)];
  const things = items.filter((i) => i.kind !== "lane" && i.kind !== "gate" && overlaps(i, lane)).map((i) => ({
    i, a: alongX ? i.x : i.y, b: alongX ? right(i) : bottom(i), n: alongX ? i.y : i.x, f: alongX ? bottom(i) : right(i),
  }));
  let best: LaneReading = { width: far - near, pinch: null, by: [] };
  const last = Math.max(from, to - TRUCK);
  for (const t of things) {
    for (const s0 of [t.a - TRUCK + 0.01, t.a, t.b - 0.01]) {
      const s = Math.min(Math.max(s0, from), last);
      const hit = things.filter((o) => o.a < s + TRUCK && o.b > s);
      const width = Math.max(0, ...openParts(near, far, hit.map((o) => [o.n, o.f])).map(([a, b]) => b - a));
      if (width < best.width - EPS || (best.pinch === null && hit.length)) {
        const a = Math.max(from, Math.min(...hit.map((o) => o.a))), b = Math.min(to, Math.max(...hit.map((o) => o.b)));
        best = { width, by: hit.map((o) => o.i), pinch: alongX ? { x: a, y: near, w: b - a, d: far - near } : { x: near, y: a, w: far - near, d: b - a } };
      }
    }
  }
  return best;
}

export type Edge = "N" | "S" | "W" | "E";

export function gateEdge(g: Rect, b: Brief): Edge | null {
  const ns: Edge | null = g.y <= 1 ? "N" : bottom(g) >= b.siteD - 1 ? "S" : null;
  const we: Edge | null = g.x <= 1 ? "W" : right(g) >= b.siteW - 1 ? "E" : null;
  return g.w >= g.d ? ns ?? we : we ?? ns;
}

export function approach(g: Rect, b: Brief): Rect | null {
  const z = b.approachDepth;
  switch (gateEdge(g, b)) {
    case "N": return { x: g.x, y: bottom(g), w: g.w, d: z };
    case "S": return { x: g.x, y: g.y - z, w: g.w, d: z };
    case "W": return { x: right(g), y: g.y, w: z, d: g.d };
    case "E": return { x: g.x - z, y: g.y, w: z, d: g.d };
    default: return null;
  }
}

/** Gate opening, less what stands in front of it. Leftover pieces narrower than 4 ft do not count. */
export function gateWidth(g: Item, items: Item[], b: Brief): number {
  const zone = approach(g, b);
  if (!zone) return 0;
  const ns = ["N", "S"].includes(gateEdge(g, b)!);
  const hit = items.filter((i) => i.kind !== "gate" && i.kind !== "lane" && overlaps(i, zone));
  return openParts(ns ? g.x : g.y, ns ? right(g) : bottom(g), hit.map((i) => (ns ? [i.x, right(i)] : [i.y, bottom(i)])))
    .map(([p, q]) => q - p).filter((v) => v >= MIN_OPENING - EPS).reduce((s, v) => s + v, 0);
}

/** Which way a stand or deck looks: toward the side of the field it is furthest clear of. */
export function facing(i: Rect, field: Rect): Edge | null {
  const gaps: [Edge, number][] = [["S", field.y - bottom(i)], ["N", i.y - bottom(field)], ["E", field.x - right(i)], ["W", i.x - right(field)]];
  const [side, g] = gaps.reduce((a, b) => (b[1] > a[1] ? b : a));
  return g >= -EPS ? side : null;
}

const split = (i: Rect, face: Edge | null) => (face === "S" || face === "N" ? { along: i.w, deep: i.d } : { along: i.d, deep: i.w });

export function seatGrid(i: Rect, face: Edge | null) {
  const { along, deep } = split(i, face);
  return { rows: Math.floor(deep / ROW_DEPTH + EPS), per: Math.floor(along / SEAT_PITCH + EPS) };
}

export function deckGrid(i: Rect, face?: Edge | null) {
  const { along, deep } = face === undefined ? { along: Math.max(i.w, i.d), deep: Math.min(i.w, i.d) } : split(i, face);
  return { rows: Math.floor(deep / SPACE_DEPTH + EPS), per: Math.floor(along / SPACE_WIDTH + EPS) };
}

export function occupantLoad(items: Item[], seats: number, field?: Rect): number {
  let n = seats;
  for (const i of items) {
    if (i.kind === "wheelchair") {
      const g = deckGrid(i, field ? facing(i, field) : undefined);
      n += g.rows * g.per * 2;
    } else if (i.use && i.kind !== "lane" && i.kind !== "gate") n += Math.ceil(area(i) / AREA_PER_PERSON[i.use] - EPS);
  }
  return n;
}

/** California Building Code table 11B-221.2.1.1. */
export function wheelchairByCode(seats: number): number {
  if (seats < 4) return 0;
  for (const [upTo, need] of [[25, 1], [50, 2], [150, 4], [300, 5], [500, 6]]) if (seats <= upTo) return need;
  if (seats <= 5000) return 6 + Math.ceil((seats - 500) / 100);
  // The printed row above 5,000 restarts at 46, below the 51 the row before it ends on.
  return Math.max(51, 46 + Math.ceil((seats - 5000) / 200));
}

export const gatesNeeded = (people: number) => (people === 0 ? 0 : people <= 500 ? 2 : people <= 1000 ? 3 : 4);
