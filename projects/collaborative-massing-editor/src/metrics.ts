import type { Plain } from "./doc.js";
import { gridClashes, type Pair } from "./spatial.js";

export const SITE = { w: 120, d: 80, maxFar: 3, maxHeight: 45, floorHeight: 3.5 };

export type Metrics = { gfa: number; far: number; clashes: Pair[]; tooTall: string[]; offSite: string[] };

export function metrics(blocks: Plain[]): Metrics {
  const gfa = blocks.reduce((sum, b) => sum + b.size.w * b.size.d * (b.use === "parking" ? 0 : b.floors), 0);
  return {
    gfa,
    far: gfa / (SITE.w * SITE.d),
    clashes: gridClashes(blocks),
    tooTall: blocks.filter((b) => b.floors * SITE.floorHeight > SITE.maxHeight).map((b) => b.id),
    offSite: blocks
      .filter((b) => Math.abs(b.pos.x) + b.size.w / 2 > SITE.w / 2 || Math.abs(b.pos.y) + b.size.d / 2 > SITE.d / 2)
      .map((b) => b.id),
  };
}
