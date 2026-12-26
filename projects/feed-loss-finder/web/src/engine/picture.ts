/** Turns lost packets into lost pictures. */
import type { Match, Sent } from "./match";
import { rtpPayload } from "./streams";

export type Frame = {
  t: number;
  end: number;
  key: boolean;
  /** Payload bytes of the frame, packet headers not counted. */
  bytes: number;
  /** Indexes into Match.sent. */
  parts: number[];
  /** A packet of this frame was already missing on the camera side. */
  holed: boolean;
};

export type Picture = { frames: number; whole: number; keys: number; keysWhole: number; shown: number };

const u32 = (d: Uint8Array, o: number) => ((d[o] << 24) | (d[o + 1] << 16) | (d[o + 2] << 8) | d[o + 3]) >>> 0;

function startsKeyFrame(codec: string, d: Uint8Array): boolean {
  if (codec === "H.264") {
    const isIdr = (n: number) => (n & 31) === 5;
    const type = d[0] & 31;
    if (type === 28 || type === 29) return isIdr(d[1]);
    if (type === 24) {
      for (let o = 1; o + 2 < d.length; ) {
        if (isIdr(d[o + 2])) return true;
        o += 2 + ((d[o] << 8) | d[o + 1]);
      }
      return false;
    }
    return isIdr(d[0]);
  }
  const isIrap = (n: number) => n >= 16 && n <= 21;
  const type = (d[0] >> 1) & 63;
  if (type === 49) return isIrap(d[2] & 63);
  if (type === 48) {
    for (let o = 2; o + 2 < d.length; ) {
      if (isIrap((d[o + 2] >> 1) & 63)) return true;
      o += 2 + ((d[o] << 8) | d[o + 1]);
    }
    return false;
  }
  return isIrap(type);
}

/** Frames of the feed in sending order, or an empty list when the packets do not show them. */
export function findFrames(m: Match): Frame[] {
  const frames = m.kind === "rtp" && (m.stream.codec === "H.264" || m.stream.codec === "H.265") ? rtpFrames(m) : tsFrames(m);
  // A frame cut by the edge of the captures cannot be judged.
  if (m.notJudged.before && m.kind === "rtp") frames.shift();
  if (m.notJudged.after) frames.pop();
  return frames.some((f) => f.key) ? frames : [];
}

function rtpFrames(m: Match): Frame[] {
  const frames: Frame[] = [];
  const byStamp = new Map<number, Frame>();
  const holes = new Set(m.gaps.map((g) => g.seq));
  m.sent.forEach((p, k) => {
    const d = p.udp.data;
    const stamp = u32(d, 4);
    let f = byStamp.get(stamp);
    const before = holes.has((((p.seq! - 1) % 65536) + 65536) % 65536);
    if (!f) {
      f = { t: p.udp.t, end: p.udp.t, key: false, bytes: 0, parts: [], holed: false };
      byStamp.set(stamp, f);
      frames.push(f);
      // The hole lies between two frames. Without the marker bit on the last packet, the older frame lost its end.
      const older = frames[frames.length - 2];
      if (before && older) {
        const lastPart = m.sent[older.parts[older.parts.length - 1]];
        if (lastPart.udp.data[1] & 0x80) f.holed = true;
        else older.holed = true;
      }
    } else if (before) f.holed = true;
    f.end = p.udp.t;
    f.parts.push(k);
    f.bytes += p.udp.payloadLen - (d.length - rtpPayload(d).length);
    f.key ||= startsKeyFrame(m.stream.codec, rtpPayload(d));
  });
  return frames;
}

function tsFrames(m: Match): Frame[] {
  const lead = m.kind === "srt" ? 16 : m.kind === "rtp" ? 12 : 0;
  if (m.kind === "udp" || m.stream.codec !== "MPEG-TS" || m.stream.encrypted) return [];
  if (m.sent.some((p) => p.udp.data.length < p.udp.payloadLen)) return [];
  let pid = -1;
  const frames: Frame[] = [];
  let frame: Frame | null = null;
  const gapTimes = m.gaps.map((g) => g.t);
  const known = new Set<number>();
  m.sent.forEach((p, k) => {
    if (p.seq !== null && m.kind === "srt") {
      if (known.has(p.seq)) return;
      known.add(p.seq);
    }
    const d = p.udp.data;
    for (let o = lead; o + 188 <= d.length; o += 188) {
      if (d[o] !== 0x47) continue;
      const cell = ((d[o + 1] & 31) << 8) | d[o + 2];
      const adapted = (d[o + 3] & 0x20) !== 0;
      const body = o + 4 + (adapted ? 1 + d[o + 4] : 0);
      if (d[o + 1] & 0x40 && body + 4 < o + 188 && d[body] === 0 && d[body + 1] === 0 && d[body + 2] === 1 && d[body + 3] >> 4 === 0xe) {
        if (pid < 0) pid = cell;
        if (cell === pid) {
          const key = adapted && d[o + 4] > 0 && (d[o + 5] & 0x40) !== 0;
          frame = { t: p.udp.t, end: p.udp.t, key, bytes: 0, parts: [], holed: false };
          frames.push(frame);
        }
      }
      if (cell !== pid || !frame) continue;
      if (frame.parts[frame.parts.length - 1] !== k) frame.parts.push(k);
      frame.end = p.udp.t;
      frame.bytes += 184;
    }
  });
  for (const t of gapTimes) {
    const hit = frames.filter((f) => f.t <= t).pop();
    if (hit) hit.holed = true;
  }
  return frames;
}

/**
 * A strict decoder: it shows nothing until a whole key frame arrives, and after damage it waits for the next one.
 * `ok` tells for each frame whether every part arrived in time.
 */
export function watch(frames: { key: boolean }[], ok: (k: number) => boolean): Picture {
  const out = { frames: frames.length, whole: 0, keys: 0, keysWhole: 0, shown: 0 };
  let clean = false;
  frames.forEach((f, k) => {
    const whole = ok(k);
    if (whole) out.whole++;
    if (f.key) {
      out.keys++;
      if (whole) out.keysWhole++;
    }
    clean = whole && (clean || f.key);
    if (clean) out.shown++;
  });
  return out;
}

/** For SRT a frame part counts as arrived when any copy came within the agreed latency. */
export function partsInTime(m: Match, latencyMs: number | null): (part: number) => boolean {
  if (m.kind !== "srt") return (k) => m.sent[k].arrival !== null;
  const best = new Map<number, number>();
  const start = new Map<number, number>();
  for (const p of m.sent as Sent[]) {
    if (!start.has(p.seq!)) start.set(p.seq!, p.udp.t);
    if (p.arrival !== null) best.set(p.seq!, Math.min(best.get(p.seq!) ?? Infinity, p.arrival));
  }
  return (k) => {
    const q = m.sent[k].seq!;
    const at = best.get(q);
    return at !== undefined && (latencyMs === null || (at - start.get(q)!) * 1000 <= latencyMs);
  };
}
