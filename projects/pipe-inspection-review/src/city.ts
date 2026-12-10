import { rng } from "./frames";
import type { Point, Segment } from "./types";

/** A fictional town on a local metric plane (metres), origin at the south-west corner. */
export const CREEK: Point[] = [{ x: 0, y: 150 }, { x: 220, y: 210 }, { x: 430, y: 190 }, { x: 640, y: 290 }, { x: 900, y: 330 }];
export const SCHOOL: Point = { x: 610, y: 520 };
const EAST_WEST = ["Quarry Road", "Mill Street", "Chapel Lane", "Orchard Way"];
const NORTH_SOUTH = ["First Avenue", "Second Avenue", "Third Avenue", "Fourth Avenue", "Fifth Avenue"];
const COLS = [60, 255, 450, 645, 840];
const ROWS = [90, 260, 430, 600];

function build(): Segment[] {
  const r = rng(7);
  const out: Segment[] = [];
  const add = (street: string, from: Point, to: Point) => {
    const material = (["clay", "concrete", "PVC"] as const)[Math.floor(r() * 3)];
    out.push({
      id: `P${String(out.length + 101)}`,
      street,
      from,
      to,
      lengthM: Math.round(Math.hypot(to.x - from.x, to.y - from.y)),
      diameterMm: [200, 250, 300, 450, 600][Math.floor(r() * 5)],
      material,
      laid: material === "PVC" ? 1988 + Math.floor(r() * 30) : 1948 + Math.floor(r() * 35),
      seed: 1000 + out.length,
    });
  };
  ROWS.forEach((y, row) => COLS.slice(1).forEach((x, i) => add(EAST_WEST[row], { x: COLS[i], y }, { x, y })));
  COLS.forEach((x, col) => {
    if (col % 2 === 0) ROWS.slice(1).forEach((y, i) => add(NORTH_SOUTH[col], { x, y: ROWS[i] }, { x, y }));
  });
  return out;
}

export const SEGMENTS: Segment[] = build();
