export const DAY = 86_400_000;
export type Arm = "new" | "old";
export interface Session {
  home: string; provider: string; app: string; arm: Arm; started: number;
  saidFixed: boolean; called: number | null; technician: number | null;
}
export interface Cut { field: "app" | "provider"; value: string }
export interface Plan {
  /** Share of homes that should get the new version. */
  share: number;
  /** Smallest gain in first-time fixes worth shipping, as a fraction. */
  minGain: number;
  /** Days without a call or a second session before a home counts as fixed. */
  window: number;
  lastDay: number;
  leaveOut?: Cut[];
}
export interface ArmStats { homes: number; counted: number; said: number; back: number; tech: number; fixed: number; sameDay: number }
export interface Range { value: number; low: number; high: number }
export interface Judged {
  arms: Record<Arm, ArmStats>; both: number; removed: number;
  gain: number; range: Range; tech: Range; splitP: number;
  providers: { name: string; arms: Record<Arm, ArmStats>; range: Range; splitP: number }[];
  /** Share of homes that asked for help again by day 0 to 14, from homes at least 14 days old. */
  curve: Record<Arm, number[]>; curveHomes: Record<Arm, number>;
  perDay: number;
}
export type Call = "ship" | "part" | "stop" | "wait" | "repair";
export type Reason = "gain" | "delayed" | "small" | "harm" | "technicians" | "tooslow" | "young" | "open" | "split" | "both" | "oneside";
export interface Decision {
  call: Call; reason: Reason; judged: Judged;
  /** Providers where the new version does harm, and the test judged without them. */
  keepOut: string[]; rest?: Judged; culprit?: Cut; readyOn?: number;
  dashboard: { says: "ship" | "stop" | "nothing"; gain: number; rates: Record<Arm, number> };
}

const LOOK_ALPHA = 0.05;
const SPLIT_ALARM = 0.001;
const MAX_BOTH = 0.01;
export const CURVE_DAYS = 14;

/** Half width of a range that stays valid however often somebody looks (normal mixture, tau = the gain looked for). */
export function half(variance: number, tau: number, alpha: number): number {
  const t2 = tau * tau;
  return Math.sqrt(((2 * variance * (variance + t2)) / t2) * Math.log(Math.sqrt((variance + t2) / variance) / alpha));
}

function erfc(x: number): number {
  const t = 1 / (1 + 0.5 * x);
  const c = [-1.26551223, 1.00002368, 0.37409196, 0.09678418, -0.18628806, 0.27886807, -1.13520398, 1.48851587, -0.82215223, 0.17087277];
  return t * Math.exp(-x * x + c.reduceRight((s, k) => s * t + k, 0));
}
/** Chance of a split at least this uneven when the draw works. */
export function chanceP(a: number, b: number, share: number): number {
  const n = a + b;
  if (!n) return 1;
  return Math.min(1, erfc(Math.sqrt((a - n * share) ** 2 / (n * share * (1 - share)) / 2)));
}

/** P(X >= k) for a binomial, summed in logs so that large samples do not underflow. */
export function binomialTail(n: number, p: number, k: number): number {
  if (k <= 0) return 1;
  if (k > n || p <= 0) return 0;
  if (p >= 1) return 1;
  let log = n * Math.log1p(-p), below = Math.exp(log);
  const step = Math.log(p) - Math.log1p(-p);
  for (let i = 1; i < k; i++) { log += Math.log(n - i + 1) - Math.log(i) + step; below += Math.exp(log); }
  return Math.max(0, 1 - below);
}
/** Fewest homes asking again that a release with this true rate reaches in at most 1 stage of 100. */
export function rollbackLine(n: number, p: number): number {
  let lo = 0, hi = n + 1;
  while (lo < hi) { const m = (lo + hi) >> 1; if (binomialTail(n, p, m) <= 0.01) hi = m; else lo = m + 1; }
  return lo;
}
/** The rate that this line catches nine times in ten. */
export function expandLine(n: number, line: number): number {
  let lo = 0, hi = 1;
  for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (binomialTail(n, m, line) >= 0.9) hi = m; else lo = m; }
  return hi;
}

interface Home { first: Session; next: number | null; technician: number | null }
const empty = (): ArmStats => ({ homes: 0, counted: 0, said: 0, back: 0, tech: 0, fixed: 0, sameDay: 0 });
const earliest = (...t: (number | null)[]) => t.reduce<number | null>((a, b) => (b === null ? a : a === null || b < a ? b : a), null);

export const isOut = (s: Session, cuts: Cut[] = []) => cuts.some((c) => s[c.field] === c.value);

/** One entry per home: its first session, and the first time it asked for help again. */
export function toHomes(log: Session[]): { homes: Home[]; both: number } {
  const seen = new Map<string, Session[]>();
  for (const s of log) { const l = seen.get(s.home); if (l) l.push(s); else seen.set(s.home, [s]); }
  const homes: Home[] = [];
  let both = 0;
  for (const l of seen.values()) {
    if (l.some((s) => s.arm !== l[0].arm)) { both++; continue; }
    if (l.length > 1) l.sort((a, b) => a.started - b.started);
    const technician = earliest(...l.map((s) => s.technician));
    homes.push({ first: l[0], technician, next: earliest(...l.map((s) => s.called), ...l.slice(1).map((s) => s.started), technician) });
  }
  return { homes, both };
}

function add(a: ArmStats, h: Home, window: number, now: number) {
  a.homes++;
  if (h.first.started + window * DAY > now) return;
  const until = h.first.started + window * DAY, back = h.next !== null && h.next <= until;
  a.counted++;
  if (h.first.saidFixed) a.said++;
  if (back) a.back++;
  if (h.next !== null && h.next <= h.first.started + DAY) a.sameDay++;
  if (h.technician !== null && h.technician <= until) a.tech++;
  if (h.first.saidFixed && !back) a.fixed++;
}

/** Difference between versions inside each provider, averaged by the homes that both versions have there. */
function difference(groups: Record<Arm, ArmStats>[], pick: "fixed" | "tech", tau: number, alpha: number): Range {
  let d = 0, v = 0, w = 0;
  for (const { new: n, old: o } of groups) {
    if (!n.counted || !o.counted) continue;
    const weight = (n.counted * o.counted) / (n.counted + o.counted);
    // Half a home on each side keeps the spread above zero when nobody or everybody was fixed.
    const spread = (a: ArmStats) => { const p = (a[pick] + 0.5) / (a.counted + 1); return (p * (1 - p)) / a.counted; };
    d += weight * (n[pick] / n.counted - o[pick] / o.counted);
    v += weight * weight * (spread(n) + spread(o));
    w += weight;
  }
  if (!w) return { value: 0, low: -1, high: 1 };
  const value = d / w, h = half(v / (w * w), tau, alpha);
  return { value, low: Math.max(-1, value - h), high: Math.min(1, value + h) };
}

export function judge(log: Session[], plan: Plan, now: number): Judged {
  const kept = plan.leaveOut?.length ? log.filter((s) => !isOut(s, plan.leaveOut)) : log;
  const { homes, both } = toHomes(kept);
  const groups = new Map<string, Record<Arm, ArmStats>>();
  const arms = { new: empty(), old: empty() };
  const curve = { new: Array(CURVE_DAYS + 1).fill(0) as number[], old: Array(CURVE_DAYS + 1).fill(0) as number[] };
  const curveHomes = { new: 0, old: 0 };
  let recent = 0, earliestStart = now;
  for (const h of homes) {
    const { arm, provider, started } = h.first;
    let g = groups.get(provider);
    if (!g) groups.set(provider, (g = { new: empty(), old: empty() }));
    add(arms[arm], h, plan.window, now);
    add(g[arm], h, plan.window, now);
    if (started < earliestStart) earliestStart = started;
    if (started > now - 14 * DAY) recent++;
    if (started + CURVE_DAYS * DAY <= now) {
      curveHomes[arm]++;
      if (h.next !== null) for (let d = Math.max(0, Math.ceil((h.next - started) / DAY)); d <= CURVE_DAYS; d++) curve[arm][d]++;
    }
  }
  for (const a of ["new", "old"] as Arm[]) curve[a] = curve[a].map((x) => (curveHomes[a] ? x / curveHomes[a] : 0));
  const list = [...groups.entries()].sort((a, b) => a[0].localeCompare(b[0]));
  const range = difference(list.map((x) => x[1]), "fixed", plan.minGain, LOOK_ALPHA);
  return {
    arms, both, removed: log.length - kept.length, gain: range.value, range,
    tech: difference(list.map((x) => x[1]), "tech", plan.minGain, LOOK_ALPHA),
    splitP: chanceP(arms.new.homes, arms.old.homes, plan.share),
    providers: list.map(([name, a]) => ({ name, arms: a, range: difference([a], "fixed", plan.minGain, LOOK_ALPHA / list.length), splitP: chanceP(a.new.homes, a.old.homes, plan.share) })),
    curve, curveHomes, perDay: recent / Math.min(14, Math.max(1, (now - earliestStart) / DAY)),
  };
}

export function dashboard(log: Session[]): Decision["dashboard"] {
  const n = { new: 0, old: 0 }, said = { new: 0, old: 0 };
  for (const s of log) { n[s.arm]++; if (s.saidFixed) said[s.arm]++; }
  const rates = { new: n.new ? said.new / n.new : 0, old: n.old ? said.old / n.old : 0 };
  const gain = rates.new - rates.old;
  const se = Math.sqrt((rates.new * (1 - rates.new)) / (n.new || 1) + (rates.old * (1 - rates.old)) / (n.old || 1));
  return { rates, gain, says: !n.new || !n.old || Math.abs(gain) <= 1.96 * se ? "nothing" : gain > 0 ? "ship" : "stop" };
}

/** The one app version or provider without which the split is right again, if there is one. */
function findCulprit(log: Session[], plan: Plan): Cut | undefined {
  const kept = log.filter((s) => !isOut(s, plan.leaveOut));
  const { homes } = toHomes(kept);
  const all = { new: 0, old: 0 }, by = new Map<string, { cut: Cut; new: number; old: number }>();
  for (const { first } of homes) {
    all[first.arm]++;
    for (const field of ["app", "provider"] as const) {
      const key = `${field} ${first[field]}`, g = by.get(key) ?? { cut: { field, value: first[field] }, new: 0, old: 0 };
      g[first.arm]++; by.set(key, g);
    }
  }
  return [...by.values()].map((g) => ({ g, own: chanceP(g.new, g.old, plan.share), rest: chanceP(all.new - g.new, all.old - g.old, plan.share), left: all.new + all.old - g.new - g.old }))
    .filter((x) => x.left > 0 && x.own < SPLIT_ALARM && x.rest >= SPLIT_ALARM).sort((a, b) => b.rest - a.rest)[0]?.g.cut;
}

/** The day the range would settle if the difference and the traffic stay as they are now. */
function settles(j: Judged, plan: Plan, now: number): number | undefined {
  const counted = j.arms.new.counted + j.arms.old.counted, homes = j.arms.new.homes + j.arms.old.homes;
  if (!counted || j.perDay <= 0) return undefined;
  const width = (j.range.high - j.range.low) / 2;
  let variance = 1e-9, top = 1;
  while (top - variance > 1e-9) { const m = (variance + top) / 2; if (half(m, plan.minGain, LOOK_ALPHA) > width) top = m; else variance = m; }
  for (let k = 1; k < 2000; k *= 1.01) {
    const h = half(variance / k, plan.minGain, LOOK_ALPHA);
    if (j.gain - h > 0 || j.gain + h < plan.minGain) return Math.max(now + DAY, now + ((counted * k - homes) / j.perDay + plan.window) * DAY);
  }
  return undefined;
}

export function decide(log: Session[], plan: Plan, now: number): Decision {
  const judged = judge(log, plan, now), { arms, tech, both } = judged;
  const say = (call: Call, reason: Reason, more: Partial<Decision> = {}): Decision =>
    ({ call, reason, judged, keepOut: [], dashboard: dash, ...more });
  const dash = dashboard(log);
  if (!arms.new.homes || !arms.old.homes) return say("repair", "oneside");
  if (both > MAX_BOTH * (arms.new.homes + arms.old.homes + both)) return say("repair", "both");
  if (judged.splitP < SPLIT_ALARM) return say("repair", "split", { culprit: findCulprit(log, plan) });
  if (!arms.new.counted || !arms.old.counted) return say("wait", "young", { readyOn: now + plan.window * DAY });
  if (tech.low > 0) return say("stop", "technicians");
  const hurt = judged.providers.filter((p) => p.range.high < 0).map((p) => p.name);
  if (hurt.length === judged.providers.length) return say("stop", "harm");
  // A provider that is hurt is switched off, so the call is about the others.
  const rest = hurt.length ? judge(log, { ...plan, leaveOut: [...(plan.leaveOut ?? []), ...hurt.map((value) => ({ field: "provider" as const, value }))] }, now) : undefined;
  const { arms: a, range: r } = rest ?? judged, more = { keepOut: hurt, rest };
  if (!a.new.counted || !a.old.counted) return say("wait", "young", { ...more, readyOn: now + plan.window * DAY });
  if (r.high < 0) return say("stop", "harm", more);
  if (r.high < plan.minGain) {
    const cameBack = (x: ArmStats) => (x.said ? (x.said - x.fixed) / x.said : 0);
    return say("stop", dash.says === "ship" && cameBack(a.new) > cameBack(a.old) ? "delayed" : "small", more);
  }
  if (r.low > 0) return say(rest ? "part" : "ship", "gain", more);
  const readyOn = settles(rest ?? judged, plan, now);
  if (readyOn === undefined || readyOn > plan.lastDay) return say("stop", "tooslow", { ...more, readyOn });
  return say("wait", "open", { ...more, readyOn });
}
