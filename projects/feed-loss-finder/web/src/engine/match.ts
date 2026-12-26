/** Lines up one feed across two captures. Addresses, ports and clocks may differ between them. */
import { CaptureError, type Capture } from "./pcap";
import { explainNoFeed, findStreams, type Item, type Kind, type Stream } from "./streams";

export type Sent = Item & {
  /** Arrival in the clock of the first capture, less the smallest delay seen; null when it never arrived. */
  arrival: number | null;
  partial: boolean;
};

export type Match = {
  kind: Kind;
  stream: Stream;
  far: Stream;
  /** Sent packets that the second capture was in a position to see. */
  sent: Sent[];
  notJudged: { before: number; after: number };
  /** Packets missing from the first capture's own sequence and from the second: lost before the first capture. */
  gaps: { t: number; seq: number | null }[];
  /** Packets the first capture skipped although they arrived later on. */
  skipped: number;
  clockMs: number;
  duplicates: number;
  reordered: number;
};

export type Pair = { near: Stream; far: Stream; common: number };

function payloadCap(...captures: Capture[]) {
  let cap = Infinity;
  for (const c of captures) for (const p of c.udp) if (p.data.length < p.payloadLen) cap = Math.min(cap, Math.max(16, p.data.length));
  return cap;
}

export function pairStreams(near: Capture, far: Capture): Pair[] {
  const cap = payloadCap(near, far);
  const a = findStreams(near, cap);
  const b = findStreams(far, cap);
  if (!a.length) throw new CaptureError(`No feed in the camera-side capture. ${explainNoFeed(near)}`);
  if (!b.length && far.udp.length === 0) throw new CaptureError(`No feed in the far-side capture. ${explainNoFeed(far)}`);
  const pairs: Pair[] = [];
  for (const s of a) {
    const keys = new Set(s.items.map((i) => i.key));
    let best: Pair | null = null;
    for (const r of b) {
      if (r.kind !== s.kind || (s.kind === "rtp" || s.kind === "srt" ? r.id !== s.id : false)) continue;
      const common = r.items.reduce((n, i) => n + (keys.has(i.key) ? 1 : 0), 0);
      if (common >= 5 && common > (best?.common ?? 0)) best = { near: s, far: r, common };
    }
    if (best) pairs.push(best);
  }
  if (!pairs.length) {
    const names = (list: Stream[]) => list.slice(0, 3).map((s) => `${s.kind.toUpperCase()} to ${s.to} (${s.items.length} packets)`).join(", ");
    throw new CaptureError(
      `No packet of the feed is in both captures. Camera side: ${names(a)}. Far side: ${b.length ? names(b) : explainNoFeed(far)} ` +
        "Either the captures were taken at different times, or nothing gets through: then check route, NAT and firewall for this port first.");
  }
  return pairs.sort((x, y) => y.near.bytes - x.near.bytes);
}

export function matchPair(near: Capture, far: Capture, { near: s, far: r }: Pair): Match {
  const lists = new Map<string, Item[]>();
  for (const i of r.items) lists.set(i.key, [...(lists.get(i.key) ?? []), i]);
  const mine = new Map<string, number>();
  for (const i of s.items) mine.set(i.key, (mine.get(i.key) ?? 0) + 1);

  const delays = s.items.filter((i) => mine.get(i.key) === 1 && lists.get(i.key)?.length === 1)
    .map((i) => lists.get(i.key)![0].udp.t - i.udp.t).sort((x, y) => x - y);
  if (delays.length < 5) throw new CaptureError("Too few packets are in both captures to line them up.");
  const least = delays[0];
  const middle = delays[delays.length >> 1];
  const most = delays[delays.length - 1];

  // The same content can be sent twice (resends, null packets); pair each copy with the arrival nearest in time.
  const slack = Math.max(0.05, most - least);
  const used = new Set<Item>();
  const arrivals = s.items.map((i): Item | null => {
    const all = lists.get(i.key) ?? [];
    const once = all.length === 1 && mine.get(i.key) === 1;
    const hit = once ? all[0] : all.find((x) => !used.has(x) && Math.abs(x.udp.t - i.udp.t - middle) <= slack) ?? null;
    if (hit) used.add(hit);
    return hit;
  });

  const seen = s.items.filter((_, k) => arrivals[k]).map((i) => i.udp.t);
  const from = Math.min(Math.min(...seen.slice(0, 1)), far.first - least);
  const to = Math.max(seen[seen.length - 1], far.last - most);
  const notJudged = { before: 0, after: 0 };
  const sent: Sent[] = [];
  s.items.forEach((i, k) => {
    if (i.udp.t < from) notJudged.before++;
    else if (i.udp.t > to) notJudged.after++;
    else {
      const a = arrivals[k];
      const partial = a !== null && a.udp.partial && !i.udp.partial;
      sent.push({ ...i, arrival: a && !partial ? a.udp.t - least : null, partial });
    }
  });

  let reordered = 0;
  let high = -Infinity;
  for (const i of r.items) {
    if (i.seq === null || i.resend) continue;
    if (i.seq < high) reordered++;
    else high = i.seq;
  }
  const keys = new Set(s.items.map((i) => i.key));
  const extra = r.items.filter((i) => !used.has(i));
  const inWindow = extra.filter((i) => i.udp.t - middle >= s.items[0].udp.t && i.udp.t - middle <= s.items[s.items.length - 1].udp.t);
  const { gaps, skipped } = findGaps(s, r, from, to);
  return {
    kind: s.kind, stream: s, far: r, sent, notJudged, gaps, reordered, clockMs: least * 1000,
    duplicates: inWindow.filter((i) => keys.has(i.key)).length, skipped: skipped + (s.kind === "rtp" ? 0 : inWindow.filter((i) => !keys.has(i.key)).length),
  };
}

function findGaps(s: Stream, r: Stream, from: number, to: number) {
  if (s.kind === "ts") return { gaps: tsGaps(s, from, to), skipped: 0 };
  if (s.kind === "udp") return { gaps: [], skipped: 0 };
  const inside = s.items.filter((i) => i.udp.t >= from && i.udp.t <= to && i.seq !== null);
  if (!inside.length) return { gaps: [], skipped: 0 };
  const modulus = s.kind === "rtp" ? 65536 : 2 ** 31;
  const mod = (n: number) => ((n % modulus) + modulus) % modulus;
  const mine = new Map(inside.map((i) => [i.seq!, i.udp.t]));
  const arrived = new Set(r.items.map((i) => mod(i.seq!)));
  let lo = Infinity;
  let hi = -Infinity;
  for (const i of inside) {
    lo = Math.min(lo, i.seq!);
    hi = Math.max(hi, i.seq!);
  }
  const gaps: { t: number; seq: number | null }[] = [];
  let skipped = 0;
  let t = inside[0].udp.t;
  // A jump of thousands is a restarted sender, not loss.
  const jumps = hi - lo > inside.length * 20 + 3000;
  for (let q = lo; q <= hi && !jumps; q++) {
    const at = mine.get(q);
    if (at !== undefined) t = at;
    else if (arrived.has(mod(q))) skipped++;
    else gaps.push({ t, seq: mod(q) });
  }
  return { gaps, skipped };
}

/** MPEG-TS has no packet number, only a 4-bit counter per PID: this finds that something is missing, not how much. */
function tsGaps(s: Stream, from: number, to: number) {
  const gaps: { t: number; seq: number | null }[] = [];
  const last = new Map<number, number>();
  for (const { udp } of s.items) {
    if (udp.data.length < udp.payloadLen) return [];
    let broken = false;
    for (let o = 0; o + 188 <= udp.data.length; o += 188) {
      const pid = ((udp.data[o + 1] & 31) << 8) | udp.data[o + 2];
      const cc = udp.data[o + 3] & 15;
      if (pid === 0x1fff || !(udp.data[o + 3] & 0x10)) continue;
      const was = last.get(pid);
      if (was !== undefined && cc !== ((was + 1) & 15) && cc !== was) broken = true;
      last.set(pid, cc);
    }
    if (broken && udp.t >= from && udp.t <= to) gaps.push({ t: udp.t, seq: null });
  }
  return gaps;
}

