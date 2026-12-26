/** Sends the captured feed once more, with other settings, over the link the captures revealed. */
import type { Report } from "./diagnose";
import { watch, type Picture } from "./picture";
import type { Kind } from "./streams";

export type Protect = "none" | "resend" | "parity";

export type Settings = {
  /** Video bitrate as a share of the captured one. */
  bitrate: number;
  /** Largest IP packet the sender makes. */
  packet: number;
  protect: Protect;
  latencyMs: number;
  matrix?: Matrix;
  /** The encoder's rate buffer in bytes. No frame, and no burst of frames, can be larger. */
  maxFrame?: number;
};

/** Parity as in SMPTE 2022-1: packets fill rows, and each row and each column gets one parity packet. */
export type Matrix = { columns: number; rows: number };

export type Outcome = {
  sent: number;
  lostPct: number;
  picture: Picture | null;
  loadKbps: number;
  delayMs: number;
  /** The feed asks for more rate, or larger packets, than any capture has seen this link carry. */
  beyondRate: boolean;
  beyondSize: boolean;
};

/** Time a receiver needs to notice a gap and ask again, on top of the round trip. */
export const ASK_MS = 10;

const UDP = 8;
export const headOf = (r: Report, kind: Kind) => r.ipHead + UDP + (kind === "srt" ? 16 : kind === "rtp" ? 12 : 0);
/** Media bytes that fit in an IP packet of this size. MPEG-TS travels in whole cells of 188 bytes. */
export const roomIn = (r: Report, packet: number, kind: Kind) => {
  const room = packet - headOf(r, kind);
  return kind === "srt" || kind === "ts" ? Math.floor(room / 188) * 188 : room;
};
/** Time from the first packet of a block to its last parity packet: column parity goes out with the next block. */
export const matrixDelayMs = (r: Report, m: Matrix) => (2 * m.columns * m.rows * 1000 * r.seconds) / r.match.sent.length;

function draw(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

type Unit = { t: number; end: number; bytes: number; key: boolean; holed: boolean };

function units(r: Report): Unit[] {
  if (r.frames.length) return r.frames.map((f) => ({ t: f.t - r.start, end: f.end - r.start, bytes: f.bytes, key: f.key, holed: f.holed }));
  const head = headOf(r, r.match.kind);
  return r.match.sent.filter((p) => !p.resend).map((p) => ({ t: p.udp.t - r.start, end: p.udp.t - r.start, bytes: p.udp.size - head, key: false, holed: false }));
}

export function replay(r: Report, s: Settings, rttMs: number): Outcome {
  const random = draw(1);
  const frames = units(r);
  const kind = s.protect === "resend" ? "srt" : r.match.kind === "srt" ? "ts" : r.match.kind;
  const head = headOf(r, kind);
  const room = Math.max(1, roomIn(r, s.packet, kind));
  const swell = kind === "srt" || kind === "ts" ? 188 / 184 : 1;

  type Pkt = { t: number; size: number; frame: number; done: boolean; born: number };
  const packets: Pkt[] = [];
  const mean = (frames.reduce((n, f) => n + f.bytes, 0) * s.bitrate) / r.seconds;
  let credit = s.maxFrame ?? Infinity;
  frames.forEach((f, k) => {
    if (s.maxFrame && k) credit = Math.min(s.maxFrame, credit + mean * (f.t - frames[k - 1].t));
    const media = Math.min(f.bytes * s.bitrate, credit);
    credit -= media;
    const bytes = Math.max(1, media * swell);
    const n = Math.ceil(bytes / room);
    for (let i = 0; i < n; i++) {
      const t = f.t + ((f.end - f.t) * i) / Math.max(1, n);
      packets.push({ t, born: t, size: head + (i < n - 1 ? room : Math.ceil(bytes - room * (n - 1))), frame: k, done: false });
    }
  });

  const parity: { at: number; size: number; covers: number[] }[] = [];
  const { columns, rows } = s.matrix ?? { columns: 10, rows: 5 };
  const block = columns * rows;
  const span = (from: number, count: number, step: number) => Array.from({ length: count }, (_, i) => from + i * step);
  if (s.protect === "parity")
    for (let k = 0; k + block <= packets.length; k += block) {
      const add = (at: number, covers: number[]) =>
        parity.push({ at: packets[Math.min(at, packets.length - 1)].t, covers, size: 16 + Math.max(...covers.map((i) => packets[i].size)) });
      for (let row = 0; row < rows; row++) add(k + row * columns + columns - 1, span(k + row * columns, columns, 1));
      for (let c = 0; c < columns; c++) add(k + block + c * rows, span(k + c, rows, columns));
    }

  let level = 0;
  let clock = 0;
  let load = 0;
  const outageAt = (t: number) => r.outages.find((o) => t >= o.from && t <= o.to);
  const cross = (t: number, size: number): boolean => {
    load += size;
    if (r.size && size > r.size.passes) return false;
    if (outageAt(t)) return false;
    if (r.rate) {
      level = Math.max(0, level - (t - clock) * r.rate.kbps * 125);
      clock = t;
      if (level + size > r.rate.queueBytes) return false;
      level += size;
    }
    return random() >= r.scatter;
  };

  // Time-ordered send queue: first copies and parity are known up front, resends join as they come due.
  type Job = { t: number; size: number; pkt?: number; parity?: number };
  const plan: Job[] = [
    ...packets.map((p, pkt) => ({ t: p.t, size: p.size, pkt })), ...parity.map((p, k) => ({ t: p.at, size: p.size, parity: k })),
  ].sort((a, b) => a.t - b.t);
  const again: Job[] = [];
  const parityOk = parity.map(() => false);
  let next = 0;
  let head2 = 0;
  while (next < plan.length || head2 < again.length) {
    const job = head2 < again.length && (next >= plan.length || again[head2].t <= plan[next].t) ? again[head2++] : plan[next++];
    const ok = cross(job.t, job.size);
    if (job.parity !== undefined) parityOk[job.parity] = ok;
    else {
      const p = packets[job.pkt!];
      if (ok) p.done = true;
      else if (s.protect === "resend") {
        // A gap shows only when a later packet arrives, so nothing is asked for until an outage ends.
        const t = Math.max(job.t, outageAt(job.t)?.to ?? 0) + (rttMs + ASK_MS) / 1000;
        if ((t - p.born) * 1000 <= s.latencyMs) {
          let at = again.length;
          while (at > head2 && again[at - 1].t > t) at--;
          again.splice(at, 0, { t, size: p.size, pkt: job.pkt });
        }
      }
    }
  }
  // A repaired packet can make the next group repairable.
  for (let again = true; again; ) {
    again = false;
    parity.forEach((p, k) => {
      const gone = p.covers.filter((i) => !packets[i].done);
      if (!parityOk[k] || gone.length !== 1) return;
      packets[gone[0]].done = true;
      again = true;
    });
  }

  const broken = new Set(packets.filter((p) => !p.done).map((p) => p.frame));
  const loadKbps = (load * 8) / 1000 / r.seconds;
  const largest = Math.max(packets.reduce((n, p) => Math.max(n, p.size), 0), parity.reduce((n, p) => Math.max(n, p.size), 0));
  return {
    sent: packets.length,
    lostPct: (100 * packets.filter((p) => !p.done).length) / packets.length,
    picture: r.frames.length ? watch(frames, (k) => !frames[k].holed && !broken.has(k)) : null,
    loadKbps,
    delayMs: s.protect === "resend" ? s.latencyMs : s.protect === "parity" ? matrixDelayMs(r, { columns, rows }) : 0,
    beyondRate: !r.rate && loadKbps > averageArrived(r) * 1.1,
    beyondSize: !r.size && largest > r.largestArrived,
  };
}

/** Average rate that got through: what this link has been seen to carry for the length of the capture. */
export const averageArrived = (r: Report) => (r.match.sent.reduce((n, p) => n + (p.arrival !== null ? p.udp.size : 0), 0) * 8) / 1000 / r.seconds;
