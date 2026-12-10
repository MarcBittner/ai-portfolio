import { CREEK, SCHOOL } from "./city";
import type { Point, Segment } from "./types";

function pointToLine(p: Point, a: Point, b: Point): number {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const t = Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy || 1)));
  return Math.hypot(p.x - a.x - t * dx, p.y - a.y - t * dy);
}

function side(a: Point, b: Point, c: Point): number {
  return Math.sign((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x));
}

/** Shortest distance between two line segments; 0 when they cross. */
export function lineDistance(a: Point, b: Point, c: Point, d: Point): number {
  if (side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0) return 0;
  return Math.min(pointToLine(a, c, d), pointToLine(b, c, d), pointToLine(c, a, b), pointToLine(d, a, b));
}

export function distanceTo(segment: Segment, place: "creek" | "school"): number {
  if (place === "school") return Math.round(pointToLine(SCHOOL, segment.from, segment.to));
  let best = Infinity;
  for (let i = 1; i < CREEK.length; i++) best = Math.min(best, lineDistance(segment.from, segment.to, CREEK[i - 1], CREEK[i]));
  return Math.round(best);
}
