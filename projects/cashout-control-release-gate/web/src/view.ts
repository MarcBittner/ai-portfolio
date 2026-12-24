import type { Assumptions, Change, Condition, Gate, Rule, State, Step, Value, Verdict } from "./types";

export const VERDICT: Record<Verdict, string> = { ship: "Ready to ship", wait: "Not enough evidence", stop: "Do not ship" };

export const money = (x: number) => `${x < -0.5 ? "\u2212" : ""}$${Math.abs(x).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

export const signed = (x: number, digits = 0) =>
  `${x > 0 ? "+" : x < 0 ? "\u2212" : ""}${Math.abs(x).toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits })}`;

export type Bar = Step & { from: number; to: number };

/** Each step starts where the one before it ended. The first and last stand on zero. All as a share of the widest point. */
export function bridgeBars(steps: Step[]): Bar[] {
  let at = 0;
  const raw = steps.map((s, i) => {
    const total = i === 0 || i === steps.length - 1;
    const start = total ? 0 : at;
    at = start + s.amount;
    return { ...s, from: Math.min(start, at), to: Math.max(start, at) };
  });
  const low = Math.min(0, ...raw.map((r) => r.from));
  const span = Math.max(1, ...raw.map((r) => r.to)) - low;
  return raw.map((r) => ({ ...r, from: (r.from - low) / span, to: (r.to - low) / span }));
}

/** Place a range, its middle and its limit on one track, always with zero in view. */
export function track(g: Gate) {
  const points = [0, g.value, g.limit, g.low ?? g.value, g.high ?? g.value];
  const low = Math.min(...points), high = Math.max(...points);
  const pad = (high - low || 1) * 0.06;
  const at = (x: number) => (x - low + pad) / (high - low + 2 * pad);
  return { low: at(g.low ?? g.value), high: at(g.high ?? g.value), value: at(g.value), limit: at(g.limit) };
}

/** What was typed goes to the server as typed if it is not a number, so the server can say what is wrong. */
export function typed(kind: "number" | "flag" | "text", value: Value): Value {
  if (kind !== "number" || typeof value !== "string") return value;
  return value.trim() === "" || Number.isNaN(Number(value)) ? value : Number(value);
}

export function payload(change: Change, signals: State["signals"]): Change {
  if (change.kind === "remove") return change;
  const conditions = change.rule.conditions.map((c) => ({ ...c, value: typed(signals[c.signal].kind, c.value) }));
  return { kind: "set", rule: { ...change.rule, conditions } };
}

export function newCondition(signal: string, signals: State["signals"], partners: string[]): Condition {
  const kind = signals[signal].kind;
  if (kind === "flag") return { signal, op: "is", value: true };
  if (kind === "text") return { signal, op: "is", value: partners[0] ?? "" };
  return { signal, op: ">=", value: 1 };
}

export function newRule(policy: Rule[]): Rule {
  const used = new Set(["R1", "R2", "R3", "R4", "R5", ...policy.map((r) => r.id)]);
  let n = 6;
  while (used.has(`R${n}`)) n++;
  return { id: `R${n}`, name: "New rule", action: "verify", conditions: [{ signal: "accounts_on_device", op: ">=", value: 3 }] };
}

export const COSTS: { key: keyof Assumptions; label: string; percent?: boolean; step: number }[] = [
  { key: "user_value", label: "Cost of losing a real user, $", step: 1 },
  { key: "give_up", label: "Real users who give up at an ID check, %", percent: true, step: 1 },
  { key: "check_pass", label: "Fraudsters who pass an ID check, %", percent: true, step: 1 },
  { key: "check_cost", label: "Cost of one ID check, $", step: 0.05 },
  { key: "window_days", label: "Days a partner can still reverse", step: 1 },
  { key: "lockout_cap", label: "Limit: extra real users locked out per 1,000", step: 0.5 },
  { key: "loss_cap", label: "Limit: extra fraud paid out per week, $", step: 10 },
  { key: "min_groups", label: "Limit: separate groups needed", step: 1 },
];

export type Typed = Record<keyof Assumptions, string>;

export const toTyped = (a: Assumptions): Typed =>
  Object.fromEntries(COSTS.map((c) => [c.key, String(+(a[c.key] * (c.percent ? 100 : 1)).toFixed(4))])) as Typed;

export const fromTyped = (t: Typed): Assumptions =>
  Object.fromEntries(COSTS.map((c) => {
    const n = typed("number", t[c.key]);
    return [c.key, typeof n === "number" && c.percent ? n / 100 : n];
  })) as Assumptions;

export const otherApprover = (author: string, approvers: string[]) => approvers.find((a) => a !== author) ?? "";

export const when = (iso: string) =>
  new Date(iso.length === 10 ? `${iso}T00:00` : iso).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
