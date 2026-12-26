/** Finds the video feeds in a capture: RTP, SRT, MPEG-TS over UDP, or any other steady UDP flow. */
import type { Capture, Udp } from "./pcap";

export type Kind = "rtp" | "srt" | "ts" | "udp";

export type Item = {
  udp: Udp;
  /** Sequence number with wrap-around taken out; null when the protocol has none. */
  seq: number | null;
  key: string;
  resend: boolean;
};

export type Stream = {
  id: string;
  kind: Kind;
  from: string;
  to: string;
  items: Item[];
  bytes: number;
  codec: "H.264" | "H.265" | "MPEG-TS" | "unknown";
  encrypted: boolean;
};

export type SrtFacts = { rttMs: number | null; latencyMs: number | null };

const u16 = (d: Uint8Array, o: number) => (d[o] << 8) | d[o + 1];
const u32 = (d: Uint8Array, o: number) => ((d[o] << 24) | (d[o + 1] << 16) | (d[o + 2] << 8) | d[o + 3]) >>> 0;

export function hash(d: Uint8Array, length: number): string {
  let a = 0x811c9dc5;
  let b = 0x9747b28c;
  const n = Math.min(length, d.length);
  for (let i = 0; i < n; i++) {
    a = Math.imul(a ^ d[i], 0x01000193);
    b = Math.imul(b ^ d[i], 0x5bd1e995) ^ (b >>> 13);
  }
  return `${(a >>> 0).toString(36)}.${(b >>> 0).toString(36)}`;
}

const isTs = (p: Udp) => p.payloadLen >= 188 && p.payloadLen % 188 === 0 && p.data[0] === 0x47;
const isRtp = (p: Udp) => p.data.length >= 12 && p.data[0] >> 6 === 2 && !(p.data[1] >= 192 && p.data[1] <= 223);
const resend = (p: Udp) => (p.data[4] & 0x04) !== 0;
const isSrtData = (p: Udp) => p.data.length >= 16 && p.payloadLen > 16 && p.data[0] >> 7 === 0;

function share<T>(list: T[], test: (x: T) => boolean) {
  return list.length ? list.filter(test).length / list.length : 0;
}

/** Most sequence steps in real media are small and forward. */
function steady(seqs: number[], modulus: number) {
  let good = 0;
  for (let i = 1; i < seqs.length; i++) if ((seqs[i] - seqs[i - 1] + modulus) % modulus < 3000) good++;
  return seqs.length > 1 && good / (seqs.length - 1) > 0.7;
}

export function unwrap(values: number[], modulus: number): number[] {
  let last = values[0] ?? 0;
  let base = 0;
  return values.map((v) => {
    if (v - last < -modulus / 2) base += modulus;
    else if (v - last > modulus / 2) base -= modulus;
    last = v;
    return base + v;
  });
}

function groupBy(list: Udp[], name: (p: Udp) => string) {
  const map = new Map<string, Udp[]>();
  for (const p of list) {
    const k = name(p);
    const g = map.get(k);
    if (g) g.push(p);
    else map.set(k, [p]);
  }
  return map;
}

const at = (host: string, port: number) => (host.includes(":") ? `[${host}]:${port}` : `${host}:${port}`);

/** `cap` is how many payload bytes both captures kept, so that content is compared over the same length. */
export function findStreams(capture: Capture, cap = Infinity): Stream[] {
  const out: Stream[] = [];
  const flows = groupBy(capture.udp, (p) => `${p.src}:${p.sport}>${p.dst}:${p.dport}`);
  for (const [name, packets] of flows) {
    if (packets.length < 10) continue;
    const make = (id: string, kind: Kind, list: Udp[], seqs: number[] | null, keys: (p: Udp, i: number) => string, more: Partial<Stream> = {}) => {
      const p = list[0];
      out.push({
        id: `${kind} ${id}`, kind, from: at(p.src, p.sport), to: at(p.dst, p.dport), codec: "unknown", encrypted: false,
        items: list.map((udp, i) => ({ udp, seq: seqs ? seqs[i] : null, key: keys(udp, i), resend: false })),
        bytes: list.reduce((n, x) => n + x.size, 0), ...more,
      });
    };
    if (share(packets, isTs) > 0.9) {
      make(name, "ts", packets.filter(isTs), null, (p) => `${p.payloadLen}:${hash(p.data, cap)}`, { codec: "MPEG-TS" });
      continue;
    }
    const data = packets.filter(isSrtData);
    const sockets = groupBy(data, (p) => String(u32(p.data, 12)));
    const [socket, main] = [...sockets].sort((a, b) => b[1].length - a[1].length)[0] ?? ["", []];
    if (data.length >= 10 && main.length / data.length > 0.95 && steady(main.filter((p) => !resend(p)).map((p) => u32(p.data, 0)), 2 ** 31)) {
      const seqs = unwrap(main.map((p) => u32(p.data, 0)), 2 ** 31);
      make(socket, "srt", main, seqs, (p) => `${u32(p.data, 0)}${resend(p) ? "r" : ""}`, {
        codec: "MPEG-TS", encrypted: main.some((p) => (p.data[4] & 0x18) !== 0),
      });
      out[out.length - 1].items.forEach((i) => (i.resend = resend(i.udp)));
      continue;
    }
    let taken = 0;
    for (const [ssrc, list] of groupBy(packets.filter(isRtp), (p) => String(u32(p.data, 8)))) {
      if (list.length < 10 || !steady(list.map((p) => u16(p.data, 2)), 65536)) continue;
      taken += list.length;
      make(ssrc, "rtp", list, unwrap(list.map((p) => u16(p.data, 2)), 65536), (p) => `${u16(p.data, 2)}/${u32(p.data, 4)}`, { codec: rtpCodec(list) });
    }
    if (!taken && packets.length >= 50) make(name, "udp", packets, null, (p) => `${p.payloadLen}:${hash(p.data, cap)}`);
  }
  return out.sort((a, b) => b.bytes - a.bytes);
}

export function rtpPayload(d: Uint8Array): Uint8Array {
  let o = 12 + (d[0] & 15) * 4;
  if (d[0] & 0x10) o += 4 + u16(d, o + 2) * 4;
  return d.subarray(o);
}

function rtpCodec(list: Udp[]): Stream["codec"] {
  const heads = list.slice(0, 400).map((p) => rtpPayload(p.data)).filter((d) => d.length >= 2);
  if (!heads.length) return "unknown";
  if ((list[0].data[1] & 127) === 33 || share(heads, (d) => d[0] === 0x47) > 0.95) return "MPEG-TS";
  // Every H.265 payload starts with a two-byte header whose second byte is 1 in a stream without layers.
  if (share(heads, (d) => d[1] === 1 && (d[0] & 0x81) === 0) > 0.95) return "H.265";
  const h264 = (d: Uint8Array) => (d[0] & 0x80) === 0 && ((d[0] & 31) <= 12 || (d[0] & 31) === 24 || (d[0] & 31) === 28) && (d[0] & 31) > 0;
  return share(heads, h264) > 0.98 && share(heads, (d) => (d[0] & 31) === 28 || (d[0] & 31) === 1) > 0.5 ? "H.264" : "unknown";
}

/** Round trip and latency as the SRT endpoints themselves reported them. */
export function srtFacts(captures: Capture[]): SrtFacts {
  const rtts: number[] = [];
  let latencyMs: number | null = null;
  for (const { udp } of captures)
    for (const { data: d } of udp) {
      if (d.length >= 24 && d[0] === 0x80 && d[1] === 2 && d[2] === 0 && d[3] === 0) rtts.push(u32(d, 20) / 1000);
      // Handshake extension 2 is the listener's answer: the latency both sides agreed on.
      if (d.length >= 80 && d[0] === 0x80 && d[1] === 0 && u16(d, 64) === 2 && u16(d, 66) >= 3) latencyMs = Math.max(u16(d, 76), u16(d, 78));
    }
  rtts.sort((a, b) => a - b);
  return { rttMs: rtts.length ? rtts[rtts.length >> 1] : null, latencyMs };
}

/** Says why a capture holds no usable feed. */
export function explainNoFeed(capture: Capture): string {
  const sealed = capture.udp.filter((p) => p.data.length >= 4 && p.data[0] === 4 && p.data[1] + p.data[2] + p.data[3] === 0 && p.payloadLen % 16 === 0).length;
  if (sealed > capture.udp.length / 2 && sealed > 5) return "It holds WireGuard packets only, and those are encrypted. Capture on the LAN interface or on the tunnel interface, not on the WAN port.";
  if (capture.other["ESP (IPsec)"] || capture.udp.some((p) => p.sport === 4500 && p.dport === 4500))
    return "It holds IPsec packets, and those are encrypted. Capture on the LAN side of the gateway.";
  if (capture.other.GRE || capture.other["IP-in-IP"]) return "It holds tunnel packets. Capture inside the tunnel or on the LAN side.";
  if ((capture.other.TCP ?? 0) > capture.udp.length) return "It holds mostly TCP. TCP resends by itself, so loss shows up as delay there. This tool reads feeds over UDP.";
  return "It holds no steady UDP feed of at least 10 packets.";
}
