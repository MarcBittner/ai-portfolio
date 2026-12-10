import { detect } from "./detect";
import { renderFrame } from "./frames";
import { DEFECT_TYPES, type Box, type ClassScore } from "./types";

export function iou(a: Box, b: Box): number {
  const w = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
  const h = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  const inter = w * h;
  return inter / (a.w * a.h + b.w * b.h - inter || 1);
}

export function evaluate(frames = 200, firstSeed = 50_000): { frames: number; classes: ClassScore[] } {
  const tally = new Map(DEFECT_TYPES.map((t) => [t, { labelled: 0, found: 0, correct: 0 }]));
  for (let i = 0; i < frames; i++) {
    const { rgb, truth } = renderFrame(firstSeed + i);
    const open = [...truth];
    for (const t of truth) tally.get(t.type)!.labelled++;
    for (const d of detect(rgb)) {
      tally.get(d.type)!.found++;
      const hit = open.findIndex((t) => t.type === d.type && iou(t, d) >= 0.3);
      if (hit >= 0) {
        open.splice(hit, 1);
        tally.get(d.type)!.correct++;
      }
    }
  }
  const pct = (a: number, b: number) => (b ? Math.round((a / b) * 1000) / 10 : 0);
  return {
    frames,
    classes: DEFECT_TYPES.map((type) => {
      const t = tally.get(type)!;
      return { type, ...t, precision: pct(t.correct, t.found), recall: pct(t.correct, t.labelled) };
    }),
  };
}

if (require.main === module) console.table(evaluate().classes);
