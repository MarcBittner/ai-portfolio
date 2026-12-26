/** Reads pcap and pcapng files down to UDP packets. Fragmented IP packets are put back together. */

export type Udp = {
  t: number;
  src: string;
  dst: string;
  sport: number;
  dport: number;
  /** Length of the whole IP packet, before any fragmentation. */
  size: number;
  /** The captured part of the UDP payload; shorter than payloadLen when the capture used a snap length. */
  data: Uint8Array;
  payloadLen: number;
  fragments: number;
  /** Some fragments of this packet are missing. */
  partial: boolean;
};

export type Capture = {
  udp: Udp[];
  first: number;
  last: number;
  frames: number;
  /** Packets that are not plain UDP, counted by name. */
  other: Record<string, number>;
  /** Path MTU named by an ICMP "too big" message, if one was captured. */
  icmpMtu: number | null;
  cutShort: boolean;
};

export class CaptureError extends Error {}

type Raw = { t: number; link: number; data: Uint8Array };

const PROTO: Record<number, string> = { 1: "ICMP", 6: "TCP", 47: "GRE", 50: "ESP (IPsec)", 58: "ICMPv6", 4: "IP-in-IP" };
const LINKS = new Set([0, 1, 12, 14, 101, 108, 113, 228, 229, 276]);

export function readCapture(buffer: ArrayBuffer | Uint8Array): Capture {
  const bytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  if (bytes.length === 0) throw new CaptureError("This file is empty.");
  if (bytes.length < 24) throw new CaptureError("This is not a pcap or pcapng file.");
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const magic = view.getUint32(0);
  const { raw, cutShort } = magic === 0x0a0d0d0a ? readNg(bytes, view) : readClassic(bytes, view, magic);
  if (raw.length === 0) throw new CaptureError("The capture file holds no packets.");
  const bad = raw.find((r) => !LINKS.has(r.link));
  if (bad) throw new CaptureError(`Link type ${bad.link} is not supported. Capture on an Ethernet or tunnel interface with tcpdump.`);
  return toUdp(raw, cutShort);
}

function readClassic(bytes: Uint8Array, view: DataView, magic: number) {
  const kinds: Record<number, [boolean, number]> = {
    0xa1b2c3d4: [false, 1e6], 0xd4c3b2a1: [true, 1e6], 0xa1b23c4d: [false, 1e9], 0x4d3cb2a1: [true, 1e9],
  };
  const kind = kinds[magic];
  if (!kind) throw new CaptureError("This is not a pcap or pcapng file.");
  const [little, unit] = kind;
  const link = view.getUint32(20, little) & 0xffff;
  const raw: Raw[] = [];
  let at = 24;
  while (at + 16 <= bytes.length) {
    const kept = view.getUint32(at + 8, little);
    if (at + 16 + kept > bytes.length) break;
    raw.push({ t: view.getUint32(at, little) + view.getUint32(at + 4, little) / unit, link, data: bytes.subarray(at + 16, at + 16 + kept) });
    at += 16 + kept;
  }
  return { raw, cutShort: at < bytes.length };
}

function readNg(bytes: Uint8Array, view: DataView) {
  const raw: Raw[] = [];
  let little = true;
  let interfaces: { link: number; unit: number }[] = [];
  let at = 0;
  while (at + 12 <= bytes.length) {
    const isHeader = view.getUint32(at) === 0x0a0d0d0a;
    if (isHeader) {
      little = view.getUint32(at + 8) === 0x4d3c2b1a;
      interfaces = [];
    }
    const type = view.getUint32(at, little);
    const length = view.getUint32(at + 4, little);
    if (length < 12 || length % 4 !== 0 || at + length > bytes.length) break;
    if (type === 1) interfaces.push({ link: view.getUint16(at + 8, little), unit: ngUnit(view, at + 16, at + length - 4, little) });
    if (type === 6 && length >= 32) {
      const from = interfaces[view.getUint32(at + 8, little)];
      const kept = view.getUint32(at + 20, little);
      if (from && 32 + kept <= length) {
        const ticks = view.getUint32(at + 12, little) * 2 ** 32 + view.getUint32(at + 16, little);
        raw.push({ t: ticks / from.unit, link: from.link, data: bytes.subarray(at + 28, at + 28 + kept) });
      }
    }
    at += length;
  }
  return { raw, cutShort: at < bytes.length };
}

function ngUnit(view: DataView, from: number, end: number, little: boolean): number {
  for (let at = from; at + 4 <= end; ) {
    const code = view.getUint16(at, little);
    const length = view.getUint16(at + 2, little);
    if (code === 0) break;
    if (code === 9 && length >= 1) {
      const v = view.getUint8(at + 4);
      return v & 0x80 ? 2 ** (v & 0x7f) : 10 ** v;
    }
    at += 4 + Math.ceil(length / 4) * 4;
  }
  return 1e6;
}

/** Offset of the IP header, or -1 when the frame carries no IP. */
function ipOffset(link: number, d: Uint8Array): number {
  const u16 = (o: number) => ((d[o] ?? 0) << 8) | (d[o + 1] ?? 0);
  const isIp = (type: number) => type === 0x0800 || type === 0x86dd;
  if (link === 1) {
    let o = 12;
    while (u16(o) === 0x8100 || u16(o) === 0x88a8) o += 4;
    return isIp(u16(o)) ? o + 2 : -1;
  }
  if (link === 113) return isIp(u16(14)) ? 16 : -1;
  if (link === 276) return isIp(u16(0)) ? 20 : -1;
  if (link === 0 || link === 108) return 4;
  return 0;
}

type Ip = { proto: number; src: string; dst: string; body: Uint8Array; bodyLen: number; header: number; id: string; offset: number; more: boolean };

function readIp(d: Uint8Array): Ip | null {
  if (d.length < 20) return null;
  const v = new DataView(d.buffer, d.byteOffset, d.byteLength);
  if (d[0] >> 4 === 4) {
    const header = (d[0] & 15) * 4;
    // Offloading network cards leave the length field at zero; then the captured length is all there is.
    const total = v.getUint16(2) || d.length;
    if (header < 20 || total < header) return null;
    const flags = v.getUint16(6);
    const src = d.subarray(12, 16).join(".");
    const dst = d.subarray(16, 20).join(".");
    return { proto: d[9], src, dst, header, body: d.subarray(header, total), bodyLen: total - header, offset: (flags & 0x1fff) * 8,
      more: (flags & 0x2000) !== 0, id: `${src}>${dst}:${d[9]}:${v.getUint16(4)}` };
  }
  if (d[0] >> 4 !== 6 || d.length < 40) return null;
  const ip6 = (o: number) => Array.from({ length: 8 }, (_, i) => v.getUint16(o + i * 2).toString(16)).join(":");
  const src = ip6(8);
  const dst = ip6(24);
  let proto = d[6];
  let at = 40;
  let offset = 0;
  let more = false;
  let id = "";
  const end = 40 + v.getUint16(4);
  while ((proto === 0 || proto === 43 || proto === 60 || proto === 44) && at + 8 <= d.length) {
    const next = d[at];
    if (proto === 44) {
      offset = v.getUint16(at + 2) & 0xfff8;
      more = (d[at + 3] & 1) !== 0;
      id = `${src}>${dst}:${v.getUint32(at + 4)}`;
      at += 8;
    } else at += (d[at + 1] + 1) * 8;
    proto = next;
  }
  if (end < at) return null;
  return { proto, src, dst, header: 40, body: d.subarray(at, end), bodyLen: end - at, offset, more, id };
}

function toUdp(raw: Raw[], cutShort: boolean): Capture {
  const udp: Udp[] = [];
  const other: Record<string, number> = {};
  const count = (name: string) => (other[name] = (other[name] ?? 0) + 1);
  const open = new Map<string, { udp: Udp; got: number; need: number | null }>();
  // Fragments that arrive before the first one, which carries the UDP header.
  const early = new Map<string, { got: number; need: number | null; count: number }>();
  let icmpMtu: number | null = null;
  let first = Infinity;
  let last = -Infinity;

  for (const { t, link, data } of raw) {
    first = Math.min(first, t);
    last = Math.max(last, t);
    const o = ipOffset(link, data);
    const ip = o < 0 ? null : readIp(data.subarray(o));
    if (!ip) {
      count("not IP");
      continue;
    }
    const b = ip.body;
    if (ip.proto !== 17) {
      count(PROTO[ip.proto] ?? `IP protocol ${ip.proto}`);
      if (b.length >= 8 && ip.proto === 1 && b[0] === 3 && b[1] === 4 && ((b[6] << 8) | b[7]) > 0) icmpMtu = (b[6] << 8) | b[7];
      if (b.length >= 8 && ip.proto === 58 && b[0] === 2) icmpMtu = (b[6] << 8) | b[7];
      continue;
    }
    const fragmented = ip.more || ip.offset > 0;
    if (ip.offset > 0) {
      const whole = open.get(ip.id);
      if (whole) {
        whole.got += ip.bodyLen;
        whole.udp.fragments++;
        if (!ip.more) whole.need = ip.offset + ip.bodyLen;
      } else {
        const e = early.get(ip.id) ?? { got: 0, need: null, count: 0 };
        early.set(ip.id, { got: e.got + ip.bodyLen, need: ip.more ? e.need : ip.offset + ip.bodyLen, count: e.count + 1 });
      }
      continue;
    }
    if (b.length < 8) continue;
    const udpLen = ((b[4] << 8) | b[5]) || ip.bodyLen;
    const p: Udp = {
      t, src: ip.src, dst: ip.dst, sport: (b[0] << 8) | b[1], dport: (b[2] << 8) | b[3], size: ip.header + udpLen,
      data: b.subarray(8, udpLen), payloadLen: udpLen - 8, fragments: 1, partial: false,
    };
    udp.push(p);
    if (fragmented) {
      const e = early.get(ip.id);
      early.delete(ip.id);
      p.fragments += e?.count ?? 0;
      settle(open.get(ip.id));
      open.set(ip.id, { udp: p, got: ip.bodyLen + (e?.got ?? 0), need: e?.need ?? null });
    }
  }
  open.forEach(settle);
  if (early.size) other["fragments without their first part"] = early.size;
  udp.sort((a, b) => a.t - b.t);
  return { udp, first, last, frames: raw.length, other, icmpMtu, cutShort };
}

function settle(x?: { udp: Udp; got: number; need: number | null }) {
  if (x) x.udp.partial = x.need === null || x.got < x.need;
}
