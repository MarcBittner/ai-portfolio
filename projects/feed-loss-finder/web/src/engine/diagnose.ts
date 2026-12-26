/** Gives each lost packet one cause. Every rule reads only the two captures. */
import { CaptureError, type Capture } from "./pcap";
import { srtFacts } from "./streams";
import { matchPair, type Match, type Pair, type Sent } from "./match";
import { findFrames, partsInTime, watch, type Frame, type Picture } from "./picture";

export type Cause = "size" | "rate" | "outage" | "scatter";
export type Finding = "size" | "rate" | "radio" | "before" | "repaired" | "clean";

export type SizeLimit = { passes: number; fails: number; count: number; named: number | null; /** The camera-side capture holds ICMP at all. */ icmpSeen: boolean; firstFragments: number };
export type RateLimit = { kbps: number; queueBytes: number; bufferSeen: boolean; full: boolean; fit: number; riseMs: number };
export type Outage = { from: number; to: number; packets: number };

export type Report = {
  match: Match;
  finding: Finding;
  start: number;
  seconds: number;
  sent: number;
  arrived: number;
  lost: number;
  before: number;
  causes: Record<Cause, number>;
  /** One entry per packet in match.sent. */
  cause: (Cause | null)[];
  size: SizeLimit | null;
  rate: RateLimit | null;
  outages: Outage[];
  /** Share of packets lost one here, one there, among those that no other cause explains. */
  scatter: number;
  sentKbps: number;
  /** Busiest second that arrived. */
  carriedKbps: number;
  largestArrived: number;
  /** IP header length: 20 for IPv4, 40 for IPv6. */
  ipHead: number;
  jitterMs: number;
  frames: Frame[];
  picture: Picture | null;
  rttMs: number | null;
  latencyMs: number | null;
  /** SRT only: packets that were lost at least once and still arrived in time, and those that did not. */
  repaired: number;
  missing: number;
  notes: string[];
};

const percentile = (sorted: number[], p: number) => (sorted.length ? sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * p))] : 0);

export function findSizeLimit(sent: Pick<Sent, "arrival" | "udp" | "partial">[], named: number | null, icmpSeen = false): SizeLimit | null {
  let passes = 0;
  for (const p of sent) if (p.arrival !== null) passes = Math.max(passes, p.udp.size);
  if (!passes) return null;
  const above = sent.filter((p) => p.udp.size > passes);
  const below = sent.length - above.length;
  const lostBelow = sent.filter((p) => p.udp.size <= passes && p.arrival === null).length;
  // How likely all the largest packets would be lost if size did not matter.
  const chance = Math.max(lostBelow, 1) / below;
  if (above.length < 5 || chance ** above.length > 1e-4) return null;
  return {
    passes, fails: above.reduce((n, p) => Math.min(n, p.udp.size), Infinity), count: above.length, named, icmpSeen,
    firstFragments: above.filter((p) => p.partial).length,
  };
}

/** Runs in which nothing arrived for 200 ms or more although the camera kept sending. */
export function findOutages(sent: { t: number; lost: boolean }[]): { from: number; to: number; first: number; last: number }[] {
  const lost = sent.filter((p) => p.lost).length;
  const out = [];
  for (let i = 0; i < sent.length; i++) {
    if (!sent[i].lost) continue;
    let j = i;
    while (j + 1 < sent.length && sent[j + 1].lost) j++;
    const n = j - i + 1;
    const elsewhere = Math.max(0.01, (lost - n) / Math.max(1, sent.length - n));
    if (n >= 5 && sent[j].t - sent[i].t >= 0.2 && elsewhere ** n < 1e-3) out.push({ from: sent[i].t, to: sent[j].t, first: i, last: j });
    i = j;
  }
  return out;
}

/** Up to n packets for the fit: from shortly before the first drop, which shows the buffer filling, or else where most were lost. */
function worstStretch<T extends { lost: boolean }>(all: T[], n: number): T[] {
  if (all.length <= n) return all;
  let now = all.slice(0, n).filter((p) => p.lost).length;
  let most = now;
  let from = 0;
  for (let i = 1; i + n <= all.length; i++) {
    now += Number(all[i + n - 1].lost) - Number(all[i - 1].lost);
    if (now > most) [most, from] = [now, i];
  }
  const onset = Math.max(0, all.findIndex((p) => p.lost) - n / 8);
  const early = all.slice(onset, onset + n);
  return early.filter((p) => p.lost).length >= most / 2 ? early : all.slice(from, from + n);
}

/**
 * Looks for a bottleneck: a link of r kbit/s with a buffer of b bytes. For each pair it works out how full the buffer
 * was when each packet came, and predicts a drop when the packet no longer fits.
 * `fit` is hits minus false alarms: 1 is perfect, 0 is no better than chance.
 */
export function findRateLimit(all: { t: number; size: number; lost: boolean }[]) {
  const sent = worstStretch(all, 4000);
  const losses = sent.filter((p) => p.lost).length;
  const passed = sent.length - losses;
  if (losses < 10 || passed < 20) return null;
  const seconds = Math.max(0.5, sent[sent.length - 1].t - sent[0].t);
  const carried = (sent.reduce((n, p) => n + (p.lost ? 0 : p.size), 0) * 8) / 1000 / seconds;
  const score = (kbps: number, queueBytes: number, full: boolean) => {
    let level = full ? queueBytes : 0;
    let last = sent[0].t;
    let hit = 0;
    let wrong = 0;
    for (const p of sent) {
      level = Math.max(0, level - (p.t - last) * kbps * 125);
      last = p.t;
      if (level + p.size > queueBytes) {
        if (p.lost) hit++;
        else wrong++;
      }
      // The level follows what really got through, so one wrong guess does not spoil the next.
      if (!p.lost) level = Math.min(queueBytes, level + p.size);
    }
    return { kbps, queueBytes, full, fit: hit / losses - wrong / passed };
  };
  type Try = ReturnType<typeof score>;
  const better = (a: Try, b: Try) => (b.fit > a.fit ? b : a);
  const scan = (rates: number[], queues: number[], full: boolean) => queues.map((q) => rates.map((r) => score(r, q, full)).reduce(better));
  const steps = (middle: number, factor: number, each: number) => Array.from({ length: each * 2 + 1 }, (_, i) => middle * factor ** (i - each));
  const rates = Array.from({ length: 31 }, (_, i) => carried * 0.7 * 1.05 ** i);
  const queues = Array.from({ length: 28 }, (_, i) => 3000 * 1.3 ** i);
  // A link that is full all the time looks alike with a small and a large buffer at first sight, so several start values are refined.
  // The capture may also begin while the buffer is already full.
  const best = [...scan(rates, queues, false), ...scan(rates, queues, true)].sort((a, b) => b.fit - a.fit).slice(0, 6).map((start) => {
    const near = scan(steps(start.kbps, 1.01, 4), steps(start.queueBytes, 1.07, 4), start.full).reduce(better, start);
    return scan(steps(near.kbps, 1.002, 5), steps(near.queueBytes, 1.015, 4), near.full).reduce(better, near);
  }).reduce(better);
  if (best.fit < Math.max(0.7, 2.4 / Math.sqrt(losses))) return null;
  // When a buffer four times as large explains the drops as well, the link was full throughout and its size stays unknown.
  return { ...best, bufferSeen: best.fit - score(best.kbps, best.queueBytes * 4, true).fit > 0.005 };
}

export function diagnose(near: Capture, far: Capture, pair: Pair): Report {
  const match = matchPair(near, far, pair);
  const { sent, gaps } = match;
  if (match.skipped > Math.max(20, sent.length / 10) && match.skipped > 2 * sent.filter((p) => p.arrival === null).length)
    throw new CaptureError(
      `${match.skipped.toLocaleString("en-US")} packets are only in the far-side capture. The two files are probably swapped: swap them and compare again. ` +
        "If they are not, the camera-side capture dropped packets itself. Take it again on a less busy machine.");
  const start = sent[0].udp.t;
  const seconds = Math.max(0.001, sent[sent.length - 1].udp.t - start);
  const cause: (Cause | null)[] = sent.map(() => null);
  const size = findSizeLimit(sent, near.icmpMtu, Boolean(near.other.ICMP || near.other.ICMPv6));
  if (size) sent.forEach((p, k) => p.udp.size > size.passes && (cause[k] = "size"));

  const rest = sent.map((p, k) => ({ k, t: p.udp.t, size: p.udp.size, lost: p.arrival === null })).filter((p) => cause[p.k] !== "size");
  const outages: Outage[] = findOutages(rest).map((o) => {
    for (let i = o.first; i <= o.last; i++) cause[rest[i].k] = "outage";
    return { from: o.from - start, to: o.to - start, packets: o.last - o.first + 1 };
  });
  const open = rest.filter((p) => cause[p.k] === null);
  const delays = sent.filter((p) => p.arrival !== null).map((p) => (p.arrival! - p.udp.t) * 1000).sort((a, b) => a - b);
  const jitterMs = percentile(delays, 0.95);
  const found = findRateLimit(open);
  const rate: RateLimit | null = found && { ...found, riseMs: percentile(delays, 0.95) };
  if (rate) {
    let level = rate.full ? rate.queueBytes : 0;
    let last = open[0].t;
    for (const p of open) {
      level = Math.max(0, level - (p.t - last) * rate.kbps * 125);
      last = p.t;
      if (!p.lost) level = Math.min(rate.queueBytes, level + p.size);
      // The fitted buffer is a few kilobytes off at any moment, so a nearly full one counts as full.
      else cause[p.k] = level + p.size > rate.queueBytes * 0.75 ? "rate" : "scatter";
    }
  } else for (const p of open) if (p.lost) cause[p.k] = "scatter";

  const causes = { size: 0, rate: 0, outage: 0, scatter: 0 };
  for (const c of cause) if (c) causes[c]++;
  const lost = causes.size + causes.rate + causes.outage + causes.scatter;

  const facts = match.kind === "srt" ? srtFacts([near, far]) : { rttMs: null, latencyMs: null };
  const frames = findFrames(match);
  const inTime = partsInTime(match, facts.latencyMs);
  const picture = frames.length ? watch(frames, (k) => !frames[k].holed && frames[k].parts.every(inTime)) : null;

  let repaired = 0;
  let missing = lost;
  if (match.kind === "srt") {
    const hurt = new Set(sent.filter((p) => p.arrival === null).map((p) => p.seq));
    const firsts = new Map<number, number>();
    sent.forEach((p, k) => p.seq !== null && !firsts.has(p.seq) && firsts.set(p.seq, k));
    missing = [...firsts].filter(([, k]) => !inTime(k)).length;
    repaired = [...firsts].filter(([q, k]) => hurt.has(q) && inTime(k)).length;
  }

  const radio = causes.outage + causes.scatter;
  let finding: Finding = "clean";
  if (match.kind === "srt" && missing === 0 && lost > 0) finding = "repaired";
  // Packets that are too big die whatever else happens, and while they do the link never carries its full load.
  else if (causes.size) finding = "size";
  else if (gaps.length > Math.max(causes.rate, radio)) finding = "before";
  else if (causes.rate && causes.rate >= radio) finding = "rate";
  else if (radio) finding = "radio";

  return {
    match, finding, start, seconds, sent: sent.length, arrived: sent.length - lost, lost, before: gaps.length, causes, cause, size, rate, outages,
    scatter: open.length ? causes.scatter / open.length : 0,
    sentKbps: kbps(sent, seconds), carriedKbps: busiest(sent), largestArrived: sent.reduce((n, p) => (p.arrival !== null ? Math.max(n, p.udp.size) : n), 0),
    ipHead: sent[0].udp.src.includes(":") ? 40 : 20, jitterMs, frames, picture, ...facts, repaired, missing, notes: notes(near, far, match, lost),
  };
}

const kbps = (list: Sent[], seconds: number) => (list.reduce((n, p) => n + p.udp.size, 0) * 8) / 1000 / seconds;

function busiest(sent: Sent[]) {
  const got = sent.filter((p) => p.arrival !== null).map((p) => ({ t: p.arrival!, size: p.udp.size })).sort((a, b) => a.t - b.t);
  let sum = 0;
  let most = 0;
  let i = 0;
  for (const p of got) {
    sum += p.size;
    while (got[i].t <= p.t - 1) sum -= got[i++].size;
    most = Math.max(most, sum);
  }
  return (most * 8) / 1000;
}

function notes(near: Capture, far: Capture, m: Match, lost: number): string[] {
  const out: string[] = [];
  if (m.skipped >= 5 && m.skipped > lost * 2)
    out.push(`${m.skipped} packets are only in the far-side capture. The camera-side capture dropped them itself, so they do not count as lost.`);
  if (near.cutShort || far.cutShort) out.push("A capture file ends in the middle of a packet. Everything before that was read.");
  if (m.notJudged.after > 20)
    out.push(`${m.notJudged.after} packets were sent after the last moment the far side can vouch for. They are not counted: the far capture may have stopped first, or the feed died there.`);
  if (m.duplicates) out.push(`${m.duplicates} packets arrived twice.`);
  if (m.reordered) out.push(`${m.reordered} packets arrived out of order.`);
  const pieces = m.sent.filter((p) => p.udp.fragments > 1).length;
  if (pieces) out.push(`${pieces} packets left the camera as IP fragments. One lost fragment loses the whole packet.`);
  if (m.kind === "ts" && m.gaps.length) out.push("MPEG-TS counts only to 16, so the number of gaps on the camera side is a minimum.");
  return out;
}
