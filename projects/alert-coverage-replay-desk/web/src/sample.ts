import { DAY, offset, type Alert, type Desk, type Log, type Severity } from "./model";

const H = 60;
// rule, severity, alerts a day, usual minutes, share the agent calls harmless, real ones among those, busiest hour UTC
const RULES: [string, Severity, number, number, number, number, number][] = [
  ["Login burst on the web shop", "medium", 64, 13, 0.92, 3, 2],
  ["Phishing mail reported by staff", "medium", 44, 15, 0.75, 9, 15],
  ["Malware blocked on a laptop", "low", 38, 8, 0.96, 0, 9],
  ["Port scan from the internet", "low", 30, 5, 0.99, 0, 5],
  ["Laptop protection stopped", "medium", 24, 12, 0.8, 1, 6],
  ["Sign-in from two countries", "high", 16, 18, 0.62, 0, 4],
  ["Password spray on staff accounts", "high", 9, 15, 0.5, 2, 5],
  ["Data sent to private storage", "high", 7, 25, 0.4, 1, 17],
  ["New admin in a cloud account", "high", 6, 22, 0.45, 0, 20],
  ["Store till calls an unknown address", "critical", 4, 25, 0.3, 1, 5],
  ["Cloud key used from a new country", "critical", 3, 20, 0.3, 0, 5],
  ["Ransomware behaviour on a server", "critical", 0.7, 35, 0, 0, 4],
];

/** Four invented weeks from a fixed seed, so every visitor starts with the same log. */
export function sampleLog(): Log {
  let state = 20261102;
  const random = () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const days = 28;
  const alerts: Alert[] = [];
  for (const [rule, severity, perDay, minutes, harmless, misses, peak] of RULES) {
    const mine: Alert[] = [];
    for (let n = Math.round(perDay * days); n > 0;) {
      const at = Math.floor(random() * days * DAY);
      // Half as many at the quiet end of the day as at the busy hour.
      if (random() > 0.75 + 0.25 * Math.cos(((at / H - peak) * Math.PI) / 12)) continue;
      const agent = random() < harmless ? "harmless" : "escalate";
      mine.push({ at, rule, severity, minutes: Math.max(2, Math.round(minutes * (0.5 + random()))), agent, real: agent === "escalate" && random() < 0.35 });
      n--;
    }
    const cleared = mine.filter((a) => a.agent === "harmless");
    for (let k = 0; k < misses; k++) cleared[Math.floor(((k + 0.5) / misses) * cleared.length)].real = true;
    alerts.push(...mine);
  }
  alerts.sort((a, b) => a.at - b.at || (a.rule < b.rule ? -1 : 1));
  return { start: "2026-11-02", days, alerts };
}

export const sampleDesk = (): Desk => ({
  sites: [
    { name: "India", zone: "Asia/Kolkata", hireCost: 46_000 },
    { name: "Mexico", zone: "America/Mexico_City", hireCost: 68_000 },
    { name: "United States", zone: "America/Chicago", hireCost: 158_000 },
  ],
  shifts: [
    { id: "in", name: "India day", site: "India", start: 10 * H, length: 9 * H, weekday: 3, weekend: 2 },
    { id: "mx", name: "Mexico day", site: "Mexico", start: 7 * H, length: 9 * H, weekday: 3, weekend: 2 },
    { id: "us", name: "US evening", site: "United States", start: 13 * H + 30, length: 9 * H, weekday: 3, weekend: 2 },
  ],
  work: [
    { id: "patch", name: "Patch deadline review", site: "India", start: 10 * H + 30, length: 90, people: 3, weekend: false },
    { id: "change", name: "Platform change window", site: "Mexico", start: 13 * H, length: 120, people: 2, weekend: false },
    { id: "scan", name: "Scanner upkeep", site: "United States", start: 20 * H, length: 60, people: 1, weekend: false },
  ],
  clocks: "2026-11-02",
  limits: { critical: 15, high: 60, medium: 240, low: DAY },
  target: { critical: 0.99, high: 0.95, medium: 0.9, low: 0.9 },
  missLimit: 0.01,
  sample: 10,
  agentPrice: 0.6,
  agentRules: [],
});
/** Days in a season where every site is on that season's clocks. */
export const WINTER = "2026-11-02";
export const SUMMER = "2026-07-01";
/** A day with the clocks of the other half of the year, whatever day the log starts on. */
export const otherSeason = (d: Desk) =>
  d.sites.some((s) => offset(s.zone, SUMMER) !== offset(s.zone, WINTER) && offset(s.zone, d.clocks) === offset(s.zone, SUMMER)) ? WINTER : SUMMER;

/** Half again as many alerts: each second one happens again 40 minutes later. */
export const busier = (log: Log): Log => ({
  ...log,
  alerts: [...log.alerts, ...log.alerts.filter((_, i) => i % 2 === 0).map((a) => ({ ...a, at: Math.min(log.days * DAY - 1, a.at + 40) }))].sort((a, b) => a.at - b.at),
});
