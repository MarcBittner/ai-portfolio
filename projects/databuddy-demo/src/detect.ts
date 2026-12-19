import { sqlite } from "./db.ts";
import { BROKEN_DEVICE, DAY, FLAG_KEY, HOUR, NEW_RELEASE, SITE_ID, fmtHour } from "./model.ts";
import { clock, getFlag } from "./state.ts";

const all = (sql: string, ...p: (string | number)[]) => sqlite.query(sql).all(...p) as Record<string, any>[];

export type Metric = "sessions" | "pageviews" | "signups" | "signup_rate" | "errors";
export const METRICS: Record<Metric, { label: string; unit: string }> = {
  sessions: { label: "Sessions", unit: "" },
  pageviews: { label: "Pageviews", unit: "" },
  signups: { label: "Signups", unit: "" },
  signup_rate: { label: "Signup rate", unit: "%" },
  errors: { label: "JS errors", unit: "" },
};

type Hourly = { sessions: number; pageviews: number; signups: number; errors: number };
export function hourly(from: number, to: number, device?: string): Map<number, Hourly> {
  const m = new Map<number, Hourly>();
  for (let h = from; h < to; h += HOUR) m.set(h, { sessions: 0, pageviews: 0, signups: 0, errors: 0 });
  const rows = device
    ? all("SELECT hour, type, SUM(n) n, SUM(s) s FROM r_dev_rel WHERE site=? AND device=? AND hour>=? AND hour<? GROUP BY hour, type", SITE_ID, device, from, to)
    : all("SELECT hour, type, n, s FROM r_total WHERE site=? AND hour>=? AND hour<?", SITE_ID, from, to);
  for (const r of rows) {
    const e = m.get(r.hour)!;
    if (r.type === "pageview") { e.pageviews = r.n; e.sessions = r.s; } else if (r.type === "signup") e.signups = r.n; else e.errors = r.n;
  }
  return m;
}
const value = (h: Hourly, m: Metric) => (m === "signup_rate" ? (h.sessions ? (100 * h.signups) / h.sessions : 0) : h[m]);

const median = (a: number[]) => { const s = [...a].sort((x, y) => x - y); const n = s.length; return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : 0; };

export type Point = { hour: number; actual: number; expected: number; lo: number; hi: number; z: number };
/** Expected = median of the same hour of day over the previous 7 days; spread = max(MAD, sampling noise of the metric). */
export function series(metric: Metric, from: number, to: number, device?: string): Point[] {
  const data = hourly(from - 7 * DAY, to, device);
  const out: Point[] = [];
  for (let h = from; h < to; h += HOUR) {
    const cur = data.get(h)!;
    const hist = [1, 2, 3, 4, 5, 6, 7].map((k) => data.get(h - k * DAY)).filter((x): x is Hourly => !!x);
    if (hist.length < 3) { out.push({ hour: h, actual: value(cur, metric), expected: NaN, lo: NaN, hi: NaN, z: 0 }); continue; }
    const vals = hist.map((x) => value(x, metric));
    const med = median(vals);
    const mad = 1.4826 * median(vals.map((v) => Math.abs(v - med)));
    let noise: number;
    if (metric === "signup_rate") { const p = med / 100; noise = 100 * Math.sqrt((p * (1 - p)) / Math.max(1, cur.sessions)); } else noise = Math.sqrt(Math.max(med, 1));
    const sigma = Math.max(mad, noise, 0.5);
    const actual = value(cur, metric);
    out.push({ hour: h, actual, expected: med, lo: Math.max(0, med - 4 * sigma), hi: med + 4 * sigma, z: (actual - med) / sigma });
  }
  return out;
}

export type Episode = { metric: Metric; dir: "up" | "down"; start: number; end: number; ongoing: boolean; peakZ: number; actual: number; expected: number };
export function episodes(lastHour: number, lookbackHours = 36): Episode[] {
  const from = lastHour - (lookbackHours - 1) * HOUR;
  const out: Episode[] = [];
  for (const metric of Object.keys(METRICS) as Metric[]) {
    const pts = series(metric, from, lastHour + HOUR);
    let cur: Point[] = [];
    const flush = () => {
      if (cur.length && (cur.length >= 2 || Math.abs(cur[0].z) >= 8)) {
        const peak = cur.reduce((a, b) => (Math.abs(b.z) > Math.abs(a.z) ? b : a));
        const sum = (f: (p: Point) => number) => cur.reduce((a, p) => a + f(p), 0);
        const isRate = metric === "signup_rate";
        out.push({ metric, dir: peak.z > 0 ? "up" : "down", start: cur[0].hour, end: cur[cur.length - 1].hour, ongoing: cur[cur.length - 1].hour === lastHour, peakZ: peak.z, actual: isRate ? sum((p) => p.actual) / cur.length : sum((p) => p.actual), expected: isRate ? sum((p) => p.expected) / cur.length : sum((p) => p.expected) });
      }
      cur = [];
    };
    for (const p of pts) {
      if (Math.abs(p.z) >= 4 && (cur.length === 0 || Math.sign(p.z) === Math.sign(cur[0].z))) cur.push(p);
      else { flush(); if (Math.abs(p.z) >= 4) cur.push(p); }
    }
    flush();
  }
  return out;
}

type Slice = { key: string; sessions: number; signups: number; errors: number; expSignups: number; expErrors: number; deficit: number; excess: number };
const DIMS = {
  country: { table: "r_country", cols: ["country"] },
  ref: { table: "r_ref", cols: ["ref"] },
  device: { table: "r_dev_rel", cols: ["device", "release"] },
} as const;

function sums(table: string, cols: readonly string[], from: number, to: number): Map<string, { sessions: number; signups: number; errors: number }> {
  const sel = cols.join(", ");
  const m = new Map<string, { sessions: number; signups: number; errors: number }>();
  for (const r of all(`SELECT ${sel}, type, SUM(n) n, SUM(s) s FROM ${table} WHERE site=? AND hour>=? AND hour<? GROUP BY ${sel}, type`, SITE_ID, from, to)) {
    const k = cols.map((c) => r[c]).join(" / ");
    const e = m.get(k) ?? { sessions: 0, signups: 0, errors: 0 };
    if (r.type === "pageview") e.sessions = r.s; else if (r.type === "signup") e.signups = r.n; else e.errors = r.n;
    m.set(k, e);
  }
  return m;
}

/** Same hours of day on each of the 7 previous days, summed and divided by 7. */
function baselineSums(table: string, cols: readonly string[], start: number, end: number) {
  const tot = new Map<string, { sessions: number; signups: number; errors: number }>();
  for (let k = 1; k <= 7; k++) {
    for (const [key, v] of sums(table, cols, start - k * DAY, end + HOUR - k * DAY)) {
      const e = tot.get(key) ?? { sessions: 0, signups: 0, errors: 0 };
      e.sessions += v.sessions; e.signups += v.signups; e.errors += v.errors;
      tot.set(key, e);
    }
  }
  return tot;
}

export function attribute(dim: keyof typeof DIMS, start: number, end: number): Slice[] {
  const { table, cols } = DIMS[dim];
  const cur = sums(table, cols, start, end + HOUR);
  const base = baselineSums(table, cols, start, end);
  const devBase = new Map<string, { sessions: number; signups: number; errors: number }>();
  if (dim === "device") for (const [k, v] of base) { const d = k.split(" / ")[0]; const e = devBase.get(d) ?? { sessions: 0, signups: 0, errors: 0 }; e.sessions += v.sessions; e.signups += v.signups; e.errors += v.errors; devBase.set(d, e); }
  const out: Slice[] = [];
  for (const [key, v] of cur) {
    // A slice with no history (a release seen for the first time) borrows the baseline of its device.
    const b = base.get(key) && base.get(key)!.sessions > 0 ? base.get(key)! : dim === "device" ? devBase.get(key.split(" / ")[0]) : undefined;
    const rate = b && b.sessions ? b.signups / b.sessions : 0;
    const errRate = b && b.sessions ? b.errors / b.sessions : 0;
    const expSignups = rate * v.sessions, expErrors = errRate * v.sessions;
    out.push({ key, ...v, expSignups, expErrors, deficit: expSignups - v.signups, excess: v.errors - expErrors });
  }
  return out;
}

const pct = (x: number) => `${(100 * x).toFixed(0)}%`;
const f1 = (x: number) => x.toFixed(1);
const nf = (x: number) => Math.round(x).toLocaleString("en-US");

export function investigate() {
  const lastHour = clock.now - HOUR;
  const eps = episodes(lastHour);
  const flag = getFlag();
  const errEp = eps.filter((e) => e.metric === "errors" && e.dir === "up").sort((a, b) => b.end - a.end)[0];
  const rateEp = eps.filter((e) => e.metric === "signup_rate" && e.dir === "down").sort((a, b) => b.end - a.end)[0];
  const spikeEp = eps.filter((e) => e.metric === "sessions" && e.dir === "up").sort((a, b) => b.end - a.end)[0];
  const episodesOut = eps.sort((a, b) => b.start - a.start).map((e) => ({ ...e, label: METRICS[e.metric].label, startLabel: fmtHour(e.start), endLabel: fmtHour(e.end + HOUR) }));

  let incident: any = null;
  const anchor = errEp ?? rateEp;
  if (anchor) {
    const start = Math.min(errEp?.start ?? Infinity, rateEp?.start ?? Infinity), end = Math.max(errEp?.end ?? 0, rateEp?.end ?? 0);
    const zOf = (s: Slice) => s.deficit / Math.sqrt(Math.max(s.expSignups, 1));
    const dev = attribute("device", start, end).sort((a, b) => b.deficit - a.deficit);
    const significant = dev.filter((s) => zOf(s) >= 3);
    const totalDeficit = significant.reduce((a, s) => a + s.deficit, 0);
    const agg = dev.reduce((a, s) => ({ sess: a.sess + s.sessions, got: a.got + s.signups, exp: a.exp + s.expSignups }), { sess: 0, got: 0, exp: 0 });
    const aggZ = (agg.exp - agg.got) / Math.sqrt(Math.max(agg.exp, 1));
    const top = dev[0];
    const [topDevice, topRelease] = top.key.split(" / ");
    const errTotal = dev.reduce((a, s) => a + Math.max(0, s.excess), 0);
    const country = attribute("country", start, end).sort((a, b) => b.deficit - a.deficit);
    const msgs = all("SELECT msg, path, COUNT(*) n FROM events WHERE site=? AND ts>=? AND ts<? AND type='error' GROUP BY msg, path ORDER BY n DESC LIMIT 3", SITE_ID, start, end + HOUR);
    const deploy = all("SELECT ts, release, note FROM deploys WHERE ts<=? ORDER BY ts DESC LIMIT 1", start + HOUR)[0];
    const topShare = totalDeficit > 0 && zOf(top) >= 3 ? top.deficit / totalDeficit : 0;
    const errShare = errTotal > 0 ? top.excess / errTotal : 0;
    const minutesAfter = deploy ? Math.round((Math.max(start, deploy.ts) - deploy.ts) / 60) : null;
    const resolved = !errEp?.ongoing && !rateEp?.ongoing;
    const hours = (end - start) / HOUR + 1;
    const topRate = top.sessions ? (100 * top.signups) / top.sessions : 0, topExp = top.sessions ? (100 * top.expSignups) / top.sessions : 0;
    const causeKnown = topShare >= 0.6 && top.deficit > 20;
    const excluded = flag.excludeDevices.includes(topDevice);
    const actions = causeKnown && topRelease === NEW_RELEASE
      ? [
          { id: "flag-exclude", title: `Turn ${flag.key} off for ${topDevice} only`, detail: `Targets the slice behind ${pct(topShare)} of the damage and leaves the flag on for everyone else. Reversible in one click.`, applicable: !excluded && flag.on },
          { id: "rollback", title: `Roll back ${topRelease}`, detail: `Fixes it but also removes the rest of the release from ${nf(dev.filter((d) => d.key !== top.key).reduce((a, s) => a + s.sessions, 0))} healthy sessions. Use only if the targeted flag change does not recover the metric.`, applicable: false },
        ]
      : [];
    const slack = [
      `:rotating_light: *Signups on ${topDevice} (${topRelease}) fell to ${f1(topRate)}% of sessions, expected ${f1(topExp)}%* since ${fmtHour(start)} UTC (${hours} h)`,
      `*Who:* ${topDevice} on release ${topRelease}: ${pct(topShare)} of the ${nf(totalDeficit)} missing signups and ${pct(errShare)} of the excess JS errors. No other device or country is outside its normal range.`,
      `*Why:* ${msgs[0] ? `\`${msgs[0].msg}\` on ${msgs[0].path}, ${nf(msgs[0].n)} times.` : "no single error dominates."} ${deploy ? `Release ${deploy.release} shipped ${minutesAfter} min before onset (${deploy.note}).` : ""}`,
      `*What to do:* ${actions[0] ? actions[0].title + "." : "Review the slice below."} ${resolved ? "Metric is back inside its normal range." : ""}`,
    ].join("\n");
    incident = {
      status: resolved ? "resolved" : "open",
      start, end: end + HOUR, startLabel: fmtHour(start), endLabel: fmtHour(end + HOUR), hours,
      headline: `Signups fell for ${topDevice} on release ${topRelease}`,
      aggregate: { rate: agg.sess ? (100 * agg.got) / agg.sess : 0, expected: agg.sess ? (100 * agg.exp) / agg.sess : 0, z: -aggZ, alerts: !!rateEp },
      topRate, topExp, topZ: -zOf(top), deficit: Math.round(totalDeficit), topShare, errShare, errExcess: Math.round(errTotal),
      top: { device: topDevice, release: topRelease, sessions: top.sessions, signups: top.signups, expSignups: Math.round(top.expSignups), errors: top.errors, expErrors: Math.round(top.expErrors) },
      slices: dev.slice(0, 6).map((s) => ({ key: s.key, z: -zOf(s), sessions: s.sessions, signups: s.signups, expected: Math.round(s.expSignups), deficit: Math.round(s.deficit), errors: s.errors })),
      countries: country.slice(0, 4).map((s) => ({ key: s.key, signups: s.signups, expected: Math.round(s.expSignups), deficit: Math.round(s.deficit) })),
      errors: msgs.map((m) => ({ msg: m.msg, path: m.path, n: m.n })),
      deploy: deploy ? { ts: deploy.ts, label: fmtHour(deploy.ts), release: deploy.release, note: deploy.note, minutesBeforeOnset: minutesAfter } : null,
      causeKnown, actions, slack,
      flag: { key: flag.key, on: flag.on, excludeDevices: flag.excludeDevices },
    };
  }

  let spike: any = null;
  if (spikeEp) {
    const refs = attribute("ref", spikeEp.start, spikeEp.end);
    const baseRef = baselineSums("r_ref", ["ref"], spikeEp.start, spikeEp.end);
    const rows = refs.map((s) => { const b = baseRef.get(s.key); return { key: s.key, sessions: s.sessions, baseline: Math.round((b?.sessions ?? 0) / 7), signups: s.signups, rate: s.sessions ? s.signups / s.sessions : 0 }; });
    const excessTotal = rows.reduce((a, r) => a + Math.max(0, r.sessions - r.baseline), 0);
    const topRef = rows.sort((a, b) => b.sessions - b.baseline - (a.sessions - a.baseline))[0];
    const share = excessTotal ? (topRef.sessions - topRef.baseline) / excessTotal : 0;
    const baseRate = (() => { let s = 0, g = 0; for (const v of baseRef.values()) { s += v.sessions; g += v.signups; } return s ? g / s : 0; })();
    spike = {
      start: spikeEp.start, end: spikeEp.end + HOUR, startLabel: fmtHour(spikeEp.start), endLabel: fmtHour(spikeEp.end + HOUR),
      sessions: Math.round(spikeEp.actual), expected: Math.round(spikeEp.expected), ref: topRef.key, refShare: share,
      refRate: topRef.rate, baseRate, benign: share >= 0.6 && topRef.rate >= 0.8 * baseRate,
      verdict: share >= 0.6 && topRef.rate >= 0.8 * baseRate ? `${pct(share)} of the extra sessions come from ${topRef.key}, and they convert at ${f1(100 * topRef.rate)}% (normal is ${f1(100 * baseRate)}%). No action needed.` : "Traffic is up without a clear single source. Needs a person.",
    };
  }
  return { now: clock.now, nowLabel: fmtHour(clock.now), lastHour, episodes: episodesOut, incident, spike };
}

export const SLO_NOTE = `${FLAG_KEY}/${BROKEN_DEVICE}`;
