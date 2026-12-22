import { CALLOUTS, type Callout, type CalloutKey, type Drawing } from "./dxf.js";

export type MeasuredKey = "TUBE_HOLE_DIA" | "PLATE_THICKNESS" | "GROOVE_DEPTH";
export interface Measurement { serial: string; feature: string; value: number }
export interface Part { serial: string; stage: "machining" | "in stock" | "tubes rolled" }

const EPS = 1e-6;
export const limits = (c: Callout) => ({ lsl: c.nominal - c.minus, usl: c.nominal + c.plus });

/** Features are named by callout, with a hole number for hole diameters: TUBE_HOLE_DIA#12. */
export function calloutOf(feature: string): MeasuredKey | null {
  if (/^TUBE_HOLE_DIA#\d{1,4}$/.test(feature)) return "TUBE_HOLE_DIA";
  return feature === "PLATE_THICKNESS" || feature === "GROOVE_DEPTH" ? feature : null;
}

export interface Finding { feature: string; value: number; lsl: number; usl: number; side: "under" | "over"; action: "rework" | "review"; how: string }

/** Metal can be removed (ream a small hole, cut a shallow groove) but not put back. */
export function judge(feature: string, value: number, c: Callout): Finding | null {
  const { lsl, usl } = limits(c);
  const side = value < lsl - EPS ? "under" : value > usl + EPS ? "over" : null;
  if (!side) return null;
  const key = calloutOf(feature)!;
  const removable = side === "under" && (key === "TUBE_HOLE_DIA" || key === "GROOVE_DEPTH");
  const how = removable
    ? key === "TUBE_HOLE_DIA" ? "ream to size" : "cut the groove deeper"
    : key === "PLATE_THICKNESS" && side === "over" ? "face to thickness" : "engineering review: metal cannot be added back";
  const action = removable || (key === "PLATE_THICKNESS" && side === "over") ? "rework" : "review";
  return { feature, value, lsl, usl, side, action, how };
}

export type Disposition = "pass" | "rework" | "engineering review" | "tubes in: review";

export interface PartResult { serial: string; stage: Part["stage"]; measured: number; failsA: Finding[]; failsB: Finding[]; newFails: Finding[]; disposition: Disposition; why: string }

export function disposition(part: Part, measurements: Measurement[], a: Drawing, b: Drawing): PartResult {
  const failsA: Finding[] = [];
  const failsB: Finding[] = [];
  for (const m of measurements) {
    const key = calloutOf(m.feature);
    if (!key) continue;
    const fa = judge(m.feature, m.value, a.callouts[key]!);
    const fb = judge(m.feature, m.value, b.callouts[key]!);
    if (fa) failsA.push(fa);
    if (fb) failsB.push(fb);
  }
  const newFails = failsB.filter((f) => !failsA.some((g) => g.feature === f.feature));
  let d: Disposition = "pass";
  if (failsB.length) {
    d = part.stage === "tubes rolled" ? "tubes in: review" : failsB.some((f) => f.action === "review") ? "engineering review" : "rework";
  }
  const why = failsB.length
    ? summarise(failsB)
    : measurements.length ? "every measured feature is inside rev B" : "no measurements loaded";
  return { serial: part.serial, stage: part.stage, measured: measurements.length, failsA, failsB, newFails, disposition: d, why };
}

export function summarise(findings: Finding[]): string {
  const groups = new Map<string, Finding[]>();
  for (const f of findings) {
    const k = `${calloutOf(f.feature)}|${f.side}|${f.how}`;
    groups.set(k, [...(groups.get(k) ?? []), f]);
  }
  return [...groups.values()].map((g) => {
    const f = g[0]!;
    const key = calloutOf(f.feature)!;
    const name = CALLOUTS[key].toLowerCase();
    const count = key === "TUBE_HOLE_DIA" ? `${g.length} hole${g.length > 1 ? "s" : ""} ` : "";
    return `${count}${name} ${f.side === "under" ? "under" : "over"} limit: ${f.how}`;
  }).join("; ");
}

export interface Capability { key: MeasuredKey; n: number; mean: number; sigma: number; cpkA: number; cpkB: number }

export function cpk(values: number[], c: Callout) {
  const n = values.length;
  const mean = values.reduce((s, v) => s + v, 0) / n;
  const sigma = Math.sqrt(values.reduce((s, v) => s + (v - mean) ** 2, 0) / Math.max(1, n - 1));
  const { lsl, usl } = limits(c);
  return { n, mean, sigma, cpk: sigma > 0 ? Math.min(usl - mean, mean - lsl) / (3 * sigma) : 0 };
}

export function capability(measurements: Measurement[], a: Drawing, b: Drawing): Capability[] {
  return (["TUBE_HOLE_DIA", "PLATE_THICKNESS", "GROOVE_DEPTH"] as MeasuredKey[]).flatMap((key) => {
    const values = measurements.filter((m) => calloutOf(m.feature) === key).map((m) => m.value);
    if (values.length < 2) return [];
    const after = cpk(values, b.callouts[key]!);
    return [{ key, n: after.n, mean: after.mean, sigma: after.sigma, cpkA: cpk(values, a.callouts[key]!).cpk, cpkB: after.cpk }];
  });
}

/** Cover joint: a gasket sits in the tubesheet groove and a tongue on the cover presses into it. */
export const GASKET = { thickness: 4.5, thicknessTol: 0.2, tongue: 3.0, tongueTol: 0.05, minSqueeze: 2.0, maxSqueeze: 3.0 };

export interface StackUp { nominal: number; worstMin: number; worstMax: number; rssMin: number; rssMax: number; verdict: "ok" | "rss only" | "out" }

export function gasketStack(groove: Callout): StackUp {
  const { lsl, usl } = limits(groove);
  const mid = (lsl + usl) / 2;
  const half = (usl - lsl) / 2;
  const nominal = GASKET.thickness + GASKET.tongue - mid;
  const worst = GASKET.thicknessTol + GASKET.tongueTol + half;
  const rss = Math.hypot(GASKET.thicknessTol, GASKET.tongueTol, half);
  const inside = (t: number) => nominal - t >= GASKET.minSqueeze - EPS && nominal + t <= GASKET.maxSqueeze + EPS;
  return { nominal, worstMin: nominal - worst, worstMax: nominal + worst, rssMin: nominal - rss, rssMax: nominal + rss, verdict: inside(worst) ? "ok" : inside(rss) ? "rss only" : "out" };
}

export interface CalloutChange { key: CalloutKey; name: string; before: string; after: string; changed: boolean }

export function describe(c: Callout) {
  return c.plus || c.minus ? `${c.nominal.toFixed(2)} +${c.plus.toFixed(2)}/-${c.minus.toFixed(2)}` : `${c.nominal.toFixed(2)}`;
}

export function calloutChanges(a: Drawing, b: Drawing): CalloutChange[] {
  return (Object.keys(CALLOUTS) as CalloutKey[]).map((key) => {
    const before = describe(a.callouts[key]!);
    const after = describe(b.callouts[key]!);
    return { key, name: CALLOUTS[key], before, after, changed: before !== after };
  });
}
