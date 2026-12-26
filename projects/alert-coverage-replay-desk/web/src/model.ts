export const SEVERITIES = ["critical", "high", "medium", "low"] as const;
export type Severity = (typeof SEVERITIES)[number];

export interface Alert {
  /** Minutes since the start of the log, UTC. */
  at: number;
  rule: string;
  severity: Severity;
  /** Minutes an analyst spent on it. */
  minutes: number;
  /** The analyst's final verdict. */
  real: boolean;
  /** What the triage agent said, without acting on it. */
  agent: "harmless" | "escalate" | "";
}
export interface Site { name: string; zone: string; hireCost: number }
/** Times are minutes after midnight at the site. */
export interface Shift { id: string; name: string; site: string; start: number; length: number; weekday: number; weekend: number }
export interface OtherWork { id: string; name: string; site: string; start: number; length: number; people: number; weekend: boolean }
export interface Desk {
  sites: Site[];
  shifts: Shift[];
  work: OtherWork[];
  /** A day in the season whose clocks apply, as YYYY-MM-DD. */
  clocks: string;
  limits: Record<Severity, number>;
  /** Share of alerts to open within the limit. */
  target: Record<Severity, number>;
  /** Highest share of real alerts among those the agent closes that the company accepts. */
  missLimit: number;
  /** One in this many agent closures still goes to an analyst. */
  sample: number;
  agentPrice: number;
  /** Rules whose harmless verdicts the agent may close. */
  agentRules: string[];
}
export interface Log { start: string; days: number; alerts: Alert[] }

export const DAY = 1440;

const known = new Map<string, number>();
/** Minutes ahead of UTC at a site on a given day. */
export function offset(zone: string, day: string): number {
  const key = zone + day;
  if (!known.has(key)) known.set(key, readOffset(zone, day));
  return known.get(key)!;
}
function readOffset(zone: string, day: string): number {
  const at = new Date(day + "T12:00:00Z");
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric" })
    .formatToParts(at).map((p) => [p.type, Number(p.value)]));
  return (Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute) - at.getTime()) / 60_000;
}
export const mod = (a: number, n: number) => ((a % n) + n) % n;
export const clock = (minute: number) => {
  const m = mod(Math.round(minute), DAY);
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
};

/** Other work has to lie inside a shift of its site, or nobody would be there to do it. */
export const covered = (d: Desk, w: { site: string; start: number; length: number }) =>
  d.shifts.some((s) => s.site === w.site && s.weekday > 0 && mod(w.start - s.start, DAY) + w.length <= s.length);
