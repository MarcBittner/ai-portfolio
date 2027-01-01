/** Where each county's one mark is, for any point between the three shapes. */
import { geoIdentity } from "d3-geo";
import type { Layout, Model } from "./atlas";

export type Width = "wide" | "narrow";

type Mark = {
  /** Main outline on the map, and for each of its points the angle it takes on the dot. */
  ring: Float64Array; cos: Float64Array; sin: Float64Array;
  /** Smaller parts; they shrink into the main one. */
  rest: Float64Array[];
  cx: number; cy: number; size: number;
};

export type Scene = { width: Width; layout: Layout; marks: Mark[]; fit: { k: number; x: number; y: number } };

const MAP_BOX = [[0, 0], [0, 610], [975, 610], [975, 0], [0, 0]];
const LEAST_POINTS = 12;

function signedArea(ring: Float64Array) {
  let sum = 0;
  for (let i = 0, j = ring.length - 2; i < ring.length; j = i, i += 2) sum += ring[j] * ring[i + 1] - ring[i] * ring[j + 1];
  return sum / 2;
}

/** Splits the longest edges until a ring has enough points to look round as a dot. The shape is unchanged. */
function enough(points: number[], need: number) {
  while (points.length / 2 < need) {
    let best = 0, long = -1;
    for (let i = 0; i < points.length; i += 2) {
      const j = (i + 2) % points.length;
      const d = Math.hypot(points[j] - points[i], points[j + 1] - points[i + 1]);
      if (d > long) { long = d; best = i; }
    }
    const j = (best + 2) % points.length;
    points.splice(best + 2, 0, (points[best] + points[j]) / 2, (points[best + 1] + points[j + 1]) / 2);
  }
  return points;
}

function markOf(rings: Float64Array[], dot: number): Mark {
  // A county that becomes a large circle needs more points to look round.
  const need = Math.max(LEAST_POINTS, Math.min(48, Math.ceil(dot * 3)));
  const ring = Float64Array.from(enough(Array.from(rings[0]), need));
  const n = ring.length / 2;
  const area = signedArea(ring);
  let cx = 0, cy = 0;
  for (let i = 0, j = ring.length - 2; i < ring.length; j = i, i += 2) {
    const cross = ring[j] * ring[i + 1] - ring[i] * ring[j + 1];
    cx += (ring[j] + ring[i]) * cross; cy += (ring[j + 1] + ring[i + 1]) * cross;
  }
  cx /= 6 * area; cy /= 6 * area;
  const along = new Float64Array(n);
  let total = 0;
  for (let v = 0; v < n; v++) {
    along[v] = total;
    const w = (v + 1) % n;
    total += Math.hypot(ring[2 * w] - ring[2 * v], ring[2 * w + 1] - ring[2 * v + 1]);
  }
  const first = Math.atan2(ring[1] - cy, ring[0] - cx);
  const turn = area < 0 ? -1 : 1;
  const angle = along.map((a) => first + (turn * 2 * Math.PI * a) / total);
  return {
    ring, cos: angle.map(Math.cos), sin: angle.map(Math.sin), rest: rings.slice(1),
    cx, cy, size: Math.sqrt(Math.abs(area) / Math.PI),
  };
}

export function buildScene(model: Model, width: Width): Scene {
  const layout = model.atlas.layout[width];
  const projection = geoIdentity().fitExtent([[0, 0], [layout.W, layout.base]],
    { type: "MultiPoint", coordinates: MAP_BOX });
  const [x, y] = projection.translate();
  const fit = { k: projection.scale(), x, y };
  const marks = model.counties.map((c) => {
    const place = (ring: Float64Array) => ring.map((v, i) => v * fit.k + (i % 2 ? fit.y : fit.x));
    return markOf(c.rings.map(place), Math.sqrt(layout.k * c.now));
  });
  return { width, layout, marks, fit };
}

export const ease = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);

export function radiusOf(scene: Scene, people: number) {
  return Math.sqrt(scene.layout.k * people);
}

export function frameAt(scene: Scene, p: number, people?: (i: number) => number) {
  const t1 = ease(p), t2 = ease(p - 1);
  const { pile, people: packed, radius, k } = scene.layout;
  // The dot a county is, or is becoming.
  const dot = (i: number, now: number) => ({
    x: pile[2 * i] + (packed[2 * i] - pile[2 * i]) * t2,
    y: pile[2 * i + 1] + (packed[2 * i + 1] - pile[2 * i + 1]) * t2,
    r: radius + (Math.sqrt(k * now) - radius) * t2,
  });
  /** Writes the main outline's points into `out` and returns how many numbers it wrote. */
  const into = (i: number, out: Float64Array, now: number) => {
    const m = scene.marks[i];
    const d = dot(i, now);
    for (let v = 0; v < m.cos.length; v++) {
      const x = d.x + d.r * m.cos[v], y = d.y + d.r * m.sin[v];
      out[2 * v] = t1 === 0 ? m.ring[2 * v] : m.ring[2 * v] + (x - m.ring[2 * v]) * t1;
      out[2 * v + 1] = t1 === 0 ? m.ring[2 * v + 1] : m.ring[2 * v + 1] + (y - m.ring[2 * v + 1]) * t1;
    }
    return m.ring.length;
  };
  return {
    t1, t2, count: scene.marks.length, dot, into,
    outline(i: number) {
      const out = new Float64Array(scene.marks[i].ring.length);
      into(i, out, people ? people(i) : 0);
      return Array.from(out);
    },
    /** Center and rough radius of a mark, for rings, labels and touches. */
    mark(i: number) {
      const m = scene.marks[i], d = dot(i, people ? people(i) : 0);
      return { x: m.cx + (d.x - m.cx) * t1, y: m.cy + (d.y - m.cy) * t1, r: m.size + (d.r - m.size) * t1 };
    },
  };
}

function inside(ring: Float64Array, x: number, y: number) {
  let hit = false;
  for (let i = 0, j = ring.length - 2; i < ring.length; j = i, i += 2) {
    if (ring[i + 1] > y !== ring[j + 1] > y &&
        x < ((ring[j] - ring[i]) * (y - ring[i + 1])) / (ring[j + 1] - ring[i + 1]) + ring[i]) hit = !hit;
  }
  return hit;
}

/** The county under a point, or else the one whose edge is nearest to it. */
export function nearest(scene: Scene, p: number, x: number, y: number, people?: (i: number) => number) {
  if (p < 0.5) {
    const under = scene.marks.findIndex((m) => inside(m.ring, x, y) || m.rest.some((r) => inside(r, x, y)));
    if (under >= 0) return under;
  }
  const frame = frameAt(scene, Math.round(p), people);
  let best = 0, least = Infinity;
  for (let i = 0; i < scene.marks.length; i++) {
    const m = frame.mark(i);
    const d = Math.hypot(m.x - x, m.y - y) - m.r;
    if (d < least) { least = d; best = i; }
  }
  return best;
}
