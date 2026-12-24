import type { Grade, Scenario, Verdict } from "./types";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function clock(firstDay: string, t: number): string {
  const m = ((t % 1440) + 1440) % 1440;
  return `${DAYS[(DAYS.indexOf(firstDay) + Math.floor(t / 1440) + 7) % 7]} ${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}

/** The span the timeline shows: every window, step and backout, on whole hours. */
export function range(g: Pick<Grade, "steps" | "times">): [number, number] {
  const from = g.times.windows.map((w) => w[0]);
  const to = g.times.windows.map((w) => w[1]);
  for (const s of g.steps) {
    if (s.start === null) continue;
    from.push(s.start);
    to.push(s.start + s.minutes + s.backout);
  }
  return [Math.floor((Math.min(...from) - 20) / 60) * 60, Math.ceil((Math.max(...to) + 20) / 60) * 60];
}

export function ticks([a, b]: [number, number]): number[] {
  const step = [60, 120, 240, 480, 1440].find((s) => (b - a) / s <= 12) ?? 1440;
  const out = [];
  for (let t = (Math.floor(a / step) + 1) * step; t < b; t += step) out.push(t);
  return out;
}

export function place([a, b]: [number, number], from: number, to: number): { left: string; width: string } {
  const pct = (t: number) => (100 * (Math.min(Math.max(t, a), b) - a)) / (b - a);
  return { left: `${pct(from)}%`, width: `${Math.max(pct(to) - pct(from), 0)}%` };
}

export function withFact(sc: Scenario, path: (string | number)[], value: string | number | null): Scenario {
  const copy = structuredClone(sc);
  let node: any = copy;
  for (const p of path.slice(0, -1)) node = node[p];
  node[path[path.length - 1]] = value;
  return copy;
}

/** What an edit to the brief did to answers that were already graded. */
export function moved(before: Record<number, Verdict>, after: Record<number, Verdict>, names: Record<number, string>): string[] {
  return Object.entries(after)
    .filter(([id, v]) => names[+id] && before[+id] && before[+id] !== v)
    .map(([id, v]) => `${names[+id]} went from ${before[+id]} to ${v}`);
}

/** The state of one marking point. Findings the reader set aside stay visible, so a clean score is not mistaken for a clean plan. */
export function score(open: number, aside: number, one: string, many: string, none: string): string {
  if (open) return `${open} ${open > 1 ? many : one}`;
  return aside ? `${aside} set aside by you` : none;
}

export function steps(n: number): string {
  return `${n} step${n === 1 ? "" : "s"}`;
}
