export type Box = { id: string; pos: { x: number; y: number }; size: { w: number; d: number } };
export type Pair = [string, string];

export const overlaps = (a: Box, b: Box): boolean =>
  Math.abs(a.pos.x - b.pos.x) * 2 < a.size.w + b.size.w && Math.abs(a.pos.y - b.pos.y) * 2 < a.size.d + b.size.d;

export function bruteClashes(boxes: Box[]): Pair[] {
  const out: Pair[] = [];
  for (let i = 0; i < boxes.length; i++)
    for (let j = i + 1; j < boxes.length; j++) if (overlaps(boxes[i], boxes[j])) out.push([boxes[i].id, boxes[j].id]);
  return out;
}

/**
 * Uniform grid hash: each footprint is compared only with footprints sharing a cell.
 * A pair is reported in the one cell holding the lower corner of its intersection, so no seen-set is needed.
 */
export function gridClashes(boxes: Box[], cell = 40): Pair[] {
  const grid = new Map<number, number[]>();
  const at = (v: number) => Math.floor(v / cell);
  const key = (cx: number, cy: number) => (cx + 32768) * 65536 + (cy + 32768);
  const left = (b: Box) => b.pos.x - b.size.w / 2;
  const top = (b: Box) => b.pos.y - b.size.d / 2;
  const out: Pair[] = [];
  boxes.forEach((b, i) => {
    for (let cx = at(left(b)); cx <= at(left(b) + b.size.w); cx++)
      for (let cy = at(top(b)); cy <= at(top(b) + b.size.d); cy++) {
        const k = key(cx, cy);
        const list = grid.get(k);
        if (!list) { grid.set(k, [i]); continue; }
        for (const j of list) {
          const a = boxes[j];
          if (overlaps(a, b) && at(Math.max(left(a), left(b))) === cx && at(Math.max(top(a), top(b))) === cy)
            out.push([a.id, b.id]);
        }
        list.push(i);
      }
  });
  return out;
}

export function campus(n: number, seed = 7): Box[] {
  let s = seed;
  const rnd = () => (s = (Math.imul(s, 48271) >>> 0) % 2147483647) / 2147483647;
  const side = Math.ceil(Math.sqrt(n)) * 34;
  return Array.from({ length: n }, (_, i) => ({
    id: `b${i}`,
    pos: { x: rnd() * side, y: rnd() * side },
    size: { w: 10 + Math.floor(rnd() * 20), d: 10 + Math.floor(rnd() * 20) },
  }));
}
