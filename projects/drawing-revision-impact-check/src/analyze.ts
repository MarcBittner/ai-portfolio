import { parseDxf, type Drawing, type Hole } from "./dxf.js";
import { calloutChanges, capability, disposition, gasketStack, type Measurement, type Part } from "./engineering.js";
import { diffHoles, thinLigaments } from "./geometry.js";

export interface Timing { stage: string; ms: number; items: number }

export function analyze(dxfA: string, dxfB: string, parts: Part[], measurements: Measurement[], clock: () => number = () => performance.now()) {
  const timings: Timing[] = [];
  const timed = <T>(stage: string, items: (r: T) => number, work: () => T): T => {
    const t0 = clock();
    const r = work();
    timings.push({ stage, ms: Math.round((clock() - t0) * 100) / 100, items: items(r) });
    return r;
  };
  const [a, b] = timed("read drawings", (d: [Drawing, Drawing]) => d[0].holes.length + d[1].holes.length, () => [parseDxf(dxfA), parseDxf(dxfB)]);
  const holes = timed("compare holes", () => b.holes.length, () => diffHoles(a.holes, b.holes));
  const limit = b.callouts.MIN_LIGAMENT!.nominal;
  const ligaments = timed("check ligaments", () => b.holes.length, () => thinLigaments(b.holes, limit, b.callouts.TUBE_HOLE_DIA!.plus));
  const results = timed("check parts", () => measurements.length, () =>
    parts.map((p) => disposition(p, measurements.filter((m) => m.serial === p.serial), a, b)));
  const stats = timed("statistics", () => measurements.length, () => capability(measurements, a, b));
  const at = (h: Hole) => ({ x: h.x, y: h.y, dia: h.dia });
  return {
    revA: a.rev,
    revB: b.rev,
    holes: b.holes.map(at),
    holeChanges: {
      added: holes.added.map(at),
      removed: holes.removed.map(at),
      moved: holes.moved.map((m) => ({ from: at(m.from), to: at(m.to) })),
      resized: holes.resized.length,
    },
    ligamentLimit: limit,
    ligaments: ligaments.map((l) => ({ a: at(l.a), b: at(l.b), gap: Math.round(l.gap * 100) / 100 })),
    callouts: calloutChanges(a, b),
    parts: results,
    capability: stats,
    stack: { a: gasketStack(a.callouts.GROOVE_DEPTH!), b: gasketStack(b.callouts.GROOVE_DEPTH!) },
    timings,
  };
}
export type Analysis = ReturnType<typeof analyze>;
