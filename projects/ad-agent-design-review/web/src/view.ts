import type { Figures, LimitKey, Parts, Review, Step } from "./types";

export const NODE = { w: 176, h: 58, gapX: 74, gapY: 18, pad: 14 };

export type Box = { id: string; x: number; y: number; column: number };

/** Sources on the left, what the outside world sees on the right. Memory is read before the run, so it sits left. */
export function columns(steps: Step[]): string[][] {
  const byId = new Map(steps.map((s) => [s.id, s]));
  const level = new Map<string, number>();
  const find = (id: string): number => {
    const known = level.get(id);
    if (known !== undefined) return known;
    const s = byId.get(id)!;
    const n = s.kind === "memory" || !s.from.length ? 0 : 1 + Math.max(...s.from.map(find));
    level.set(id, n);
    return n;
  };
  steps.forEach((s) => find(s.id));
  const inner = steps.filter((s) => s.kind !== "act" && s.kind !== "reply");
  const last = 1 + Math.max(0, ...inner.map((s) => level.get(s.id)!));
  const hasEnd = inner.length < steps.length;
  const out: string[][] = Array.from({ length: last + (hasEnd ? 1 : 0) }, () => []);
  steps.forEach((s) => out[s.kind === "act" || s.kind === "reply" ? last : level.get(s.id)!].push(s.id));
  return out;
}

export function layout(steps: Step[]): { boxes: Map<string, Box>; width: number; height: number } {
  const cols = columns(steps);
  const tall = Math.max(...cols.map((c) => c.length));
  const full = tall * NODE.h + (tall - 1) * NODE.gapY;
  const boxes = new Map<string, Box>();
  cols.forEach((ids, column) => {
    const own = ids.length * NODE.h + (ids.length - 1) * NODE.gapY;
    ids.forEach((id, i) => boxes.set(id, {
      id, column, x: NODE.pad + column * (NODE.w + NODE.gapX), y: NODE.pad + (full - own) / 2 + i * (NODE.h + NODE.gapY),
    }));
  });
  const loops = steps.some((s) => s.kind === "memory");
  return { boxes, width: cols.length * NODE.w + (cols.length - 1) * NODE.gapX + 2 * NODE.pad, height: full + 2 * NODE.pad + (loops ? 26 : 0) };
}

export function edgePath(a: Box, b: Box, height: number): string {
  const x1 = a.x + NODE.w, y1 = a.y + NODE.h / 2, y2 = b.y + NODE.h / 2;
  if (b.column > a.column) {
    const bend = Math.min(60, (b.x - x1) / 2);
    return `M${x1} ${y1} C${x1 + bend} ${y1} ${b.x - bend} ${y2} ${b.x} ${y2}`;
  }
  const low = height - 10, xb = b.x + NODE.w / 2, xa = a.x + NODE.w / 2;
  return `M${xa} ${a.y + NODE.h} C${xa} ${low} ${xa} ${low} ${xa - 30} ${low} L${xb + 30} ${low} C${xb} ${low} ${xb} ${low} ${xb} ${b.y + NODE.h}`;
}

export const onPath = (path: string[], from: string, to: string) => path.some((p, i) => p === from && path[i + 1] === to);

const plain = (n: number) => Math.round(n).toLocaleString("en-US");
export const usd = (n: number) => `${n < -0.5 ? "-" : ""}$${plain(Math.abs(n))}`;
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const clip = (s: string, n: number) => (s.length > n ? `${s.slice(0, n - 1).trimEnd()}…` : s);

/** The sum behind the price of a fix, in words. */
export function sum(p: Parts, weekUsd: number): string {
  const part = (n: number, what: string) => `${n < 0 ? "minus " : ""}${Math.abs(n)} ${Math.abs(n) === 1 ? "week" : "weeks"} ${what}`;
  const run = Math.abs(p.running_usd) < 0.5 ? "Running cost does not change." : `Then 12 months at ${usd(Math.abs(p.running_usd))} ${p.running_usd < 0 ? "less" : "more"} to run.`;
  return `${part(p.build_weeks, "to build")} and ${part(p.attach_weeks, "to connect")}, at ${usd(weekUsd)} a week. ${run}`.replace(/^m/, "M");
}

export const LIMITS: Record<LimitKey, { label: string; show: (n: number) => string; step: number }> = {
  p95_ms: { label: "Slowest path, ms", show: plain, step: 100 },
  monthly_usd: { label: "Running cost a month, $", show: plain, step: 500 },
  reviewer_hours_per_day: { label: "Reviewer hours a day", show: (n) => (Math.round(n * 10) / 10).toLocaleString("en-US"), step: 1 },
};
export const LIMIT_KEYS = Object.keys(LIMITS) as LimitKey[];

export function verdict(r: Review): { word: string; line: string } {
  if (r.state === "blocked") return { word: "do not ship", line: `${count(r.findings.length, "open path")}. ${r.findings[0].title}.` };
  if (r.state === "over") return { word: "over its limits", line: `Every path is closed, but it breaks a limit: ${r.over.map((k) => LIMITS[k].label.toLowerCase()).join(", ")}.` };
  return { word: "may ship", line: r.placed.length ? `Every path is closed by ${count(r.placed.length, "control")}, inside all three limits.` : "It has no open path and needs no control." };
}

export const overLimit = (value: number, limits: Figures, k: LimitKey) => value > limits[k] + 1e-9;

/** Rounded up, so that the limit a button sets is one the fix really fits. */
export const roomFor = (needs: number) => Math.ceil(needs * 10 - 1e-6) / 10;

export const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "design";
