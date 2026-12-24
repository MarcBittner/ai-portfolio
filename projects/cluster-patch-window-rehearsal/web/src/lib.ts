export type Op = { op: string; [k: string]: unknown };
export type Fix = { label: string; ops: Op[]; check: string; commands: string[]; then: string };
export type Event = { node: string; event: "back" | "lost" | "returned"; at?: number };
export type Segment = { from: number; to: number; state: "low" | "down" };
export type Step = {
  node: string; start: number; drained: number | null; back: number | null; settled: number; latest: number | null;
  done: Event["event"] | null; state: string; log: { t: number; at: string; text: string; level: string }[];
};
export type Problem = {
  kind: string; object: string; nodes: string[]; seconds: number | null; why: string; refusal: string | null;
  fixes: Fix[]; tried: { label: string; why: string }[]; untried: boolean; seen: number; of: number;
};
export type Service = {
  id: string; kind: string; copies: number; ready: number; budget: string | null; lowest: number; down: number; worst: number;
  plan_down: number; agreed: number; stopped: boolean; segments: Segment[];
};
export type Result = {
  verdict: { level: "go" | "part" | "stop"; headline: string; detail: string };
  order: string[]; safe: string[]; held: string[]; lost: string[]; steps: Step[]; plan: Step[]; problems: Problem[];
  services: Service[]; notes: string[]; limit: number; length: number; end: number; now: number; placements: number;
  runbook: string; notice: string;
};
export type Window = {
  start: string; end: string; patch_min: number; reserve_min: number; timeout_min: number;
  order: string[]; agreed: Record<string, number>; default_agreed: number;
};
export type Applied = { label: string; ops: Op[] };

const pad = (n: number) => String(n).padStart(2, "0");
const minutesOf = (clock: string) => Number(clock.slice(0, 2)) * 60 + Number(clock.slice(3, 5));

export function clock(start: string, seconds: number) {
  const m = Math.floor(minutesOf(start) + seconds / 60);
  return `${pad(Math.floor(m / 60) % 24)}:${pad(m % 60)}`;
}

/** Minutes after the window opened. A time before the start belongs to the next day. */
export function sinceStart(start: string, time: string) {
  return (minutesOf(time) - minutesOf(start) + 1440) % 1440;
}

export function span(seconds: number) {
  if (seconds < 60) return `${Math.round(seconds)} s`;
  return `${Number((seconds / 60).toFixed(1))} min`;
}

export const short = (key: string) => key.split("/").pop() ?? key;

/** Reporting on one node means the planned nodes before it went to plan. */
export function report(log: Event[], plan: Step[], node: string, event: Event["event"], at?: number): Event[] {
  const next: Event = at === undefined ? { node, event } : { node, event, at };
  if (event === "returned") return [...log, next];
  const open = plan.filter((s) => !s.done).map((s) => s.node);
  const before = open.slice(0, open.indexOf(node)).map((n): Event => ({ node: n, event: "back" }));
  return [...log, ...before, next];
}

/** A likely time for the form: a late node 20 min after its planned return, a returning one 20 min from now. */
export function likelyTime(start: string, result: Result, node: string, event: Event["event"]) {
  const planned = result.plan.find((s) => s.node === node)?.back ?? result.now;
  return clock(start, (event === "returned" ? result.now : planned) + 20 * 60);
}

export function move(order: string[], node: string, by: -1 | 1) {
  const i = order.indexOf(node);
  const j = i + by;
  if (i < 0 || j < 0 || j >= order.length) return order;
  const next = [...order];
  [next[i], next[j]] = [next[j], next[i]];
  return next;
}

/** A value typed by hand replaces what a change had set for the same thing. */
export function without(changes: Applied[], drop: (op: Op) => boolean): Applied[] {
  return changes.map((c) => ({ ...c, ops: c.ops.filter((o) => !drop(o)) })).filter((c) => c.ops.length > 0);
}

/** Pressing the same fix again before the new answer is there must not add it twice. */
export function add(changes: Applied[], fix: Applied): Applied[] {
  return changes.some((c) => c.label === fix.label) ? changes : [...changes, { label: fix.label, ops: fix.ops }];
}

/** The state kept in this tab, or null when it is missing, cut off or from an older version of the page. */
export function readSaved<T>(text: string | null): T | null {
  try {
    const s = JSON.parse(text ?? "null");
    const whole = s && typeof s.window?.start === "string" && s.window.agreed && Array.isArray(s.window.order)
      && Array.isArray(s.changes) && Array.isArray(s.log) && (s.site === null || Array.isArray(s.site?.objects));
    return whole ? s : null;
  } catch {
    return null;
  }
}

export const WORDS: Record<string, string> = {
  patched: "patched", blocked: "drain hangs", refused: "drain refused", quorum: "etcd majority", breach: "pause too long",
  late: "too late", stuck: "not recovered", lost: "lost",
};
