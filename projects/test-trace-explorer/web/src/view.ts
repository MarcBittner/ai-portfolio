import { SETS, type SetId } from "./data";

export interface Derived { id: string; expr: string }
export interface View {
  set: SetId;
  run: number;
  compare: boolean;
  align: string;
  panels: string[][];
  derived: Derived[];
  t0: number;
  t1: number;
}

export function encodeView(v: View): string {
  return encodeURIComponent(JSON.stringify(v));
}

const strings = (x: unknown): x is string[] => Array.isArray(x) && x.length <= 12 && x.every((s) => typeof s === "string" && s.length <= 40);

/** A link is outside input: anything not shaped like a view is refused whole. */
export function decodeView(hash: string): View | null {
  try {
    const v = JSON.parse(decodeURIComponent(hash.replace(/^#/, "")));
    const ok =
      v && SETS.includes(v.set) && Number.isInteger(v.run) && v.run >= 0 && v.run < 2 && typeof v.compare === "boolean" &&
      typeof v.align === "string" && Array.isArray(v.panels) && v.panels.length <= 8 && v.panels.every(strings) &&
      Array.isArray(v.derived) && v.derived.length <= 8 &&
      v.derived.every((d: Derived) => d && typeof d.id === "string" && d.id.length <= 40 && typeof d.expr === "string" && d.expr.length <= 200) &&
      Number.isFinite(v.t0) && Number.isFinite(v.t1) && v.t1 > v.t0;
    return ok ? v : null;
  } catch {
    return null;
  }
}

export function zoom(t0: number, t1: number, factor: number, end: number, minSpan: number): [number, number] {
  const mid = (t0 + t1) / 2, span = Math.min(end, Math.max(minSpan, (t1 - t0) * factor));
  return clamp(mid - span / 2, mid + span / 2, end);
}

export function clamp(t0: number, t1: number, end: number): [number, number] {
  const span = Math.min(t1 - t0, end);
  const a = Math.max(0, Math.min(t0, end - span));
  return [a, a + span];
}
