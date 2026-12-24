import type { Dot, Lever, PlanEdit } from "./types";

/** Applies one advised change to the reader's plan. */
export const applied = (plan: PlanEdit, x: Lever): PlanEdit => {
  switch (x.kind) {
    case "design": return { ...plan, design: x.target };
    case "add": case "remove": return { ...plan, people: { ...plan.people, [x.target]: x.value! } };
    case "cut": return { ...plan, cut: [...(plan.cut ?? []).filter((t) => t !== x.target), x.target] };
    case "price": return { ...plan, price: x.value! };
    case "deadline": return { ...plan, deadline_weeks: x.value! };
  }
};

export type Change = { key: string; undo: PlanEdit };

/** Every way the plan differs from the bid file, each with the plan that takes only that change back. */
export const changes = (plan: PlanEdit): Change[] => {
  const out: Change[] = [];
  const drop = <T,>(o: Record<string, T> | undefined, k: string) => Object.fromEntries(Object.entries(o ?? {}).filter(([x]) => x !== k));
  for (const f of Object.keys(plan.known ?? {})) out.push({ key: `known:${f}`, undo: { ...plan, known: drop(plan.known, f) } });
  for (const r of Object.keys(plan.people ?? {})) out.push({ key: `people:${r}`, undo: { ...plan, people: drop(plan.people, r) } });
  for (const t of plan.cut ?? []) out.push({ key: `cut:${t}`, undo: { ...plan, cut: plan.cut!.filter((x) => x !== t) } });
  if (plan.design) out.push({ key: "design:", undo: { ...plan, design: undefined } });
  return out;
};

/** Levers worth showing: they help, or they cost nothing in odds and save real money. */
export const useful = (xs: Lever[]): Lever[] => xs.filter((x) => x.gain > 0.005 || (x.gain > -0.005 && x.cost < -5000 && x.kind !== "design")).slice(0, 6);

export type Frame = { x0: number; x1: number; y0: number; y1: number };
export const frame = (dots: Dot[], weeks: number, cost: number): Frame => {
  const xs = [...dots.map((d) => d.weeks), weeks], ys = [...dots.map((d) => d.cost), cost];
  const pad = (lo: number, hi: number) => (hi - lo || hi || 1) * 0.08;
  const [xl, xh, yl, yh] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  return { x0: xl - pad(xl, xh), x1: xh + pad(xl, xh), y0: yl - pad(yl, yh), y1: yh + pad(yl, yh) };
};

export const ticks = (lo: number, hi: number, about: number): number[] => {
  const raw = (hi - lo) / about, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw)!;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(Number(v.toPrecision(12)));
  return out;
};
