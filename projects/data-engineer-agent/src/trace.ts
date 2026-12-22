export type Span = { name: string; kind: "plan" | "tool" | "model" | "guard" | "action"; ms: number; ok: boolean; detail: string; tokensIn?: number; tokensOut?: number; costUsd?: number };

// Reference list price per million tokens, used only to show what a hosted small model would cost.
export const PRICE = { in: 0.15, out: 0.6 };
export const tokens = (s: string) => Math.ceil(s.length / 4);
export const cost = (i: number, o: number) => (i * PRICE.in + o * PRICE.out) / 1e6;

export function span<T>(trace: Span[], name: string, kind: Span["kind"], fn: () => T, detail: (v: T) => string): T {
  const t = performance.now();
  const v = fn();
  trace.push({ name, kind, ms: Math.round((performance.now() - t) * 100) / 100, ok: true, detail: detail(v) });
  return v;
}
