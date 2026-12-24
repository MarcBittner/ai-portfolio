import type { Call, Design, Service } from "./design";

export type Mode = "healthy" | "blip" | "error" | "hang";
export interface Drill { leaf: string; mode: Mode }
/** 0 the full answer, 1 a fallback answer, 2 an error */
export type Status = 0 | 1 | 2;

/**
 * What one invocation does in one drill, including work that outlives its caller.
 * `same` counts effects whose key is identical when the invocation is repeated with the same key;
 * `fresh` counts effects that are new every time.
 */
export interface Out { dur: number; st: Status; calls: number[]; same: number[]; fresh: number[] }

export interface Model {
  design: Design; services: Map<string, Service>; leaves: Service[]; drills: Drill[];
  /** Services that call others, every callee before its callers. */
  order: Service[];
}

export function compile(design: Design): Model {
  const services = new Map(design.services.map((s) => [s.name, s]));
  const order: Service[] = [], seen = new Set<Service>();
  const visit = (s: Service): void => {
    if (seen.has(s)) return;
    seen.add(s);
    for (const c of s.calls) visit(services.get(c.to)!);
    if (s.calls.length) order.push(s);
  };
  visit(services.get(design.journey.entry)!);
  const leaves = design.services.filter((s) => !s.calls.length);
  const drills: Drill[] = [{ leaf: "", mode: "healthy" }];
  for (const l of leaves) for (const mode of ["blip", "error", "hang"] as const) drills.push({ leaf: l.name, mode });
  return { design, services, leaves, drills, order };
}

export const usable = (c: Call, floor: number) => !!c.fallback?.live && (c.fallback.eval_pct ?? 100) >= floor;
export const backoff = (c: Call, attempt: number) => c.backoff_ms * 2 ** (attempt - 1);

export function leafOut(m: Model, leaf: Service, drill: Drill): Out {
  const hit = leaf.name === drill.leaf, failed = hit && (drill.mode === "error" || drill.mode === "blip");
  const at = (n: number) => m.leaves.map((l) => (l === leaf ? n : 0));
  const effect = failed || !leaf.effect ? 0 : 1;
  return {
    dur: failed ? leaf.error_ms : hit && drill.mode === "hang" ? Infinity : leaf.p99_ms,
    st: failed ? 2 : 0, calls: at(1), same: at(leaf.dedupes ? effect : 0), fresh: at(leaf.dedupes ? 0 : effect),
  };
}

/** One call with its retries and fallback. `first` is what the first attempt meets, `later` what the others meet. */
export function hopOut(c: Call, first: Out, later: Out, floor: number): Out {
  const n = first.calls.length;
  const calls = new Array<number>(n).fill(0), same = new Array<number>(n).fill(0), fresh = new Array<number>(n).fill(0);
  let t = 0, st: Status = 2;
  for (let a = 1; a <= c.attempts; a++) {
    const o = a === 1 ? first : later;
    for (let i = 0; i < n; i++) {
      calls[i] += o.calls[i];
      if (c.forwards_key) { same[i] = Math.max(same[i], o.same[i]); fresh[i] += o.fresh[i]; } else fresh[i] += o.same[i] + o.fresh[i];
    }
    const answered = o.dur <= c.timeout_ms;
    t += answered ? o.dur : c.timeout_ms;
    if (answered && o.st < 2) { st = o.st; break; }
    if (a < c.attempts) t += backoff(c, a);
  }
  if (st === 2 && usable(c, floor)) { t += c.fallback!.ms; st = 1; }
  return { dur: t, st, calls, same, fresh };
}

/** Joins the calls of a service. Parallel calls start together; the first call left without an answer ends the request. */
export function serviceOut(s: Service, hops: Out[], width: number): Out {
  const calls = new Array<number>(width).fill(0), same = new Array<number>(width).fill(0), fresh = new Array<number>(width).fill(0);
  let t = s.work_ms, st: Status = 0;
  for (let i = 0; i < hops.length && st < 2;) {
    let end = t, failed = Infinity;
    const start = t;
    do {
      const h = hops[i];
      for (let k = 0; k < width; k++) { calls[k] += h.calls[k]; same[k] += h.same[k]; fresh[k] += h.fresh[k]; }
      if (h.st === 2) failed = Math.min(failed, start + h.dur); else { end = Math.max(end, start + h.dur); if (h.st > st) st = h.st; }
      i++;
    } while (i < hops.length && s.calls[i].parallel);
    if (failed < Infinity) { t = failed; st = 2; } else t = end;
  }
  return { dur: t, st, calls, same, fresh };
}

export type Table = Map<string, Out[]>;

export const leafTable = (m: Model): Table => new Map(m.leaves.map((l) => [l.name, m.drills.map((d) => leafOut(m, l, d))]));

/** In a blip only the first call that leads to the dependency meets the error; the healthy run stands for the rest. */
export function hopRow(m: Model, s: Service, i: number, c: Call, table: Table): Out[] {
  const callee = table.get(c.to)!;
  return m.drills.map((d, k) => {
    if (d.mode !== "blip") return hopOut(c, callee[k], callee[k], m.design.journey.eval_floor_pct);
    const leaf = m.leaves.findIndex((l) => l.name === d.leaf);
    const earlier = s.calls.slice(0, i).some((x) => table.get(x.to)![k].calls[leaf] > 0);
    return hopOut(c, earlier ? callee[0] : callee[k], callee[0], m.design.journey.eval_floor_pct);
  });
}

export const serviceRow = (m: Model, s: Service, rows: Out[][]): Out[] =>
  m.drills.map((_, k) => serviceOut(s, rows.map((r) => r[k]), m.leaves.length));

export function runAll(m: Model): Table {
  const table = leafTable(m);
  for (const s of m.order) table.set(s.name, serviceRow(m, s, s.calls.map((c, i) => hopRow(m, s, i, c, table))));
  return table;
}
