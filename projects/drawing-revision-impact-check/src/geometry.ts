import type { Hole } from "./dxf.js";

/** Uniform grid hash: neighbour queries touch only adjacent cells, so ligament and matching stay near-linear in hole count. */
export class SpatialGrid<T extends { x: number; y: number }> {
  private cells = new Map<string, T[]>();
  constructor(private readonly size: number, items: T[] = []) {
    for (const item of items) this.add(item);
  }
  private key(cx: number, cy: number) { return `${cx},${cy}`; }
  add(item: T) {
    const k = this.key(Math.floor(item.x / this.size), Math.floor(item.y / this.size));
    const cell = this.cells.get(k);
    if (cell) cell.push(item);
    else this.cells.set(k, [item]);
  }
  near(x: number, y: number, radius: number): T[] {
    const out: T[] = [];
    const reach = Math.ceil(radius / this.size);
    const cx = Math.floor(x / this.size);
    const cy = Math.floor(y / this.size);
    for (let i = cx - reach; i <= cx + reach; i++) {
      for (let j = cy - reach; j <= cy + reach; j++) {
        for (const item of this.cells.get(this.key(i, j)) ?? []) {
          if (Math.hypot(item.x - x, item.y - y) <= radius) out.push(item);
        }
      }
    }
    return out;
  }
}

export interface Ligament { a: Hole; b: Hole; gap: number }

/** Thinnest wall between two holes with both at `grow` mm over drawn diameter (the worst material case). */
export function thinLigaments(holes: Hole[], limit: number, grow: number): Ligament[] {
  const maxDia = Math.max(...holes.map((h) => h.dia)) + grow;
  const grid = new SpatialGrid<Hole>(maxDia + limit);
  const out: Ligament[] = [];
  for (const hole of holes) {
    for (const other of grid.near(hole.x, hole.y, maxDia + limit)) {
      const gap = Math.hypot(hole.x - other.x, hole.y - other.y) - (hole.dia + other.dia) / 2 - grow;
      if (gap < limit) out.push({ a: other, b: hole, gap });
    }
    grid.add(hole);
  }
  return out.sort((p, q) => p.gap - q.gap);
}

export interface HoleDiff { added: Hole[]; removed: Hole[]; moved: { from: Hole; to: Hole }[]; resized: { from: Hole; to: Hole }[] }

export function diffHoles(before: Hole[], after: Hole[], moveWindow = 20, same = 0.01): HoleDiff {
  const grid = new SpatialGrid<Hole>(moveWindow, before);
  const used = new Set<Hole>();
  const diff: HoleDiff = { added: [], removed: [], moved: [], resized: [] };
  const nearest = (hole: Hole, radius: number) => grid.near(hole.x, hole.y, radius)
    .filter((h) => !used.has(h))
    .sort((p, q) => Math.hypot(p.x - hole.x, p.y - hole.y) - Math.hypot(q.x - hole.x, q.y - hole.y))[0];
  // Holes that stayed put are claimed first, so a moved hole cannot steal a neighbour's match.
  const stayed = new Map<Hole, Hole>();
  for (const hole of after) {
    const match = nearest(hole, same);
    if (match) { stayed.set(hole, match); used.add(match); }
  }
  for (const hole of after) {
    const match = stayed.get(hole) ?? nearest(hole, moveWindow);
    if (!match) { diff.added.push(hole); continue; }
    used.add(match);
    if (Math.hypot(match.x - hole.x, match.y - hole.y) > same) diff.moved.push({ from: match, to: hole });
    if (Math.abs(match.dia - hole.dia) > same) diff.resized.push({ from: match, to: hole });
  }
  diff.removed = before.filter((h) => !used.has(h));
  return diff;
}
