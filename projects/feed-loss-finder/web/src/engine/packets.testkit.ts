/** Builds captures by hand for the tests. */
export type Shape = { t: number; bytes: number[]; src?: string; dst?: string; sport?: number; dport?: number; size?: number; v6?: boolean };

const be = (v: number, n: number) => Array.from({ length: n }, (_, i) => Math.floor(v / 256 ** (n - 1 - i)) & 255);

/** RTP with a payload padded to `size` bytes of IP packet. `head` holds the first payload bytes. */
export function rtp(o: { t: number; seq: number; stamp: number; size?: number; head?: number[]; marker?: boolean; ssrc?: number }): Shape {
  const size = o.size ?? 200;
  const head = o.head ?? [0x61, 0x9a];
  const rest = Array.from({ length: size - 40 - head.length }, (_, i) => (i * 7 + o.seq) & 255);
  return { t: o.t, bytes: [0x80, (o.marker ? 0x80 : 0) | 96, ...be(o.seq & 65535, 2), ...be(o.stamp, 4), ...be(o.ssrc ?? 77, 4), ...head, ...rest] };
}

export function srt(o: { t: number; seq: number; resend?: boolean; cells?: number }): Shape {
  const cells = Array.from({ length: o.cells ?? 2 }, (_, i) => cell({ pid: 256, cc: o.seq * 2 + i })).flat();
  return { t: o.t, dport: 7001, bytes: [...be(o.seq, 4), 0xc0 | (o.resend ? 4 : 0), 0, ...be(o.seq, 2), ...be(o.seq * 1000, 4), ...be(4242, 4), ...cells] };
}

export function cell(o: { pid: number; cc: number; start?: boolean; key?: boolean }): number[] {
  const adapted = o.key ? [1, 0x40] : [];
  const pes = o.start ? [0, 0, 1, 0xe0] : [];
  const out = [0x47, (o.start ? 0x40 : 0) | (o.pid >> 8), o.pid & 255, (o.key ? 0x30 : 0x10) | (o.cc & 15), ...adapted, ...pes];
  return [...out, ...Array.from({ length: 188 - out.length }, (_, i) => (i * 3 + o.cc + o.pid) & 255)];
}

export function ipPacket(p: Shape): number[] {
  const udp = [...be(p.sport ?? 40000, 2), ...be(p.dport ?? 5004, 2), ...be(p.bytes.length + 8, 2), 0, 0, ...p.bytes];
  if (p.v6) return [0x60, 0, 0, 0, ...be(udp.length, 2), 17, 64, ...be(0x2001, 2), ...Array(13).fill(0), 1, ...be(0x2001, 2), ...Array(13).fill(0), 2, ...udp];
  const ip = (s: string) => s.split(".").map(Number);
  return [0x45, 0, ...be(udp.length + 20, 2), 0, 1, 0x40, 0, 64, 17, 0, 0, ...ip(p.src ?? "192.168.50.20"), ...ip(p.dst ?? "172.20.8.40"), ...udp];
}

/** Cuts an IPv4 packet into fragments of `room` payload bytes. */
export function fragments(p: Shape, room: number, id: number): number[][] {
  const whole = ipPacket(p);
  const body = whole.slice(20);
  const out = [];
  for (let o = 0; o < body.length; o += room) {
    const part = body.slice(o, o + room);
    const head = whole.slice(0, 20);
    head.splice(2, 6, ...be(part.length + 20, 2), ...be(id, 2), ...be((o / 8) | (o + room < body.length ? 0x2000 : 0), 2));
    out.push([...head, ...part]);
  }
  return out;
}

const ETHER = [2, 0, 0, 0, 0, 1, 2, 0, 0, 0, 0, 2, 8, 0];
export const ether = (ip: number[], type = 0x0800) => [...ETHER.slice(0, 12), ...be(type, 2), ...ip];

export function pcapOf(frames: { t: number; data: number[] }[], o: { little?: boolean; nano?: boolean; link?: number; snap?: number } = {}): Uint8Array {
  const little = o.little ?? true;
  const u32 = (v: number) => (little ? be(v, 4).reverse() : be(v, 4));
  const out = [...u32(o.nano ? 0xa1b23c4d : 0xa1b2c3d4), ...(little ? [2, 0, 4, 0] : [0, 2, 0, 4]), ...u32(0), ...u32(0), ...u32(65535), ...u32(o.link ?? 1)];
  for (const f of frames) {
    const data = f.data.slice(0, o.snap ?? 65535);
    const s = Math.floor(f.t);
    out.push(...u32(s), ...u32(Math.round((f.t - s) * (o.nano ? 1e9 : 1e6))), ...u32(data.length), ...u32(f.data.length), ...data);
  }
  return Uint8Array.from(out);
}

export function pcapNg(frames: { t: number; data: number[] }[]): Uint8Array {
  const u32 = (v: number) => be(v, 4).reverse();
  const block = (type: number, body: number[]) => {
    while (body.length % 4) body.push(0);
    return [...u32(type), ...u32(body.length + 12), ...body, ...u32(body.length + 12)];
  };
  const out = [...block(0x0a0d0d0a, [...u32(0x1a2b3c4d), 1, 0, 0, 0, ...Array(8).fill(255)]), ...block(1, [1, 0, 0, 0, ...u32(65535), 9, 0, 1, 0, 9, 0, 0, 0, 0, 0, 0, 0])];
  for (const f of frames) {
    const ns = Math.round(f.t * 1e9);
    out.push(...block(6, [...u32(0), ...u32(Math.floor(ns / 2 ** 32)), ...u32(ns % 2 ** 32), ...u32(f.data.length), ...u32(f.data.length), ...f.data]));
  }
  return Uint8Array.from(out);
}

export const capture = (list: Shape[], shift = 0, change: Partial<Shape> = {}, snap?: number) =>
  pcapOf(list.map((p) => ({ t: p.t + shift, data: p.v6 ? ether(ipPacket({ ...p, ...change }), 0x86dd) : ether(ipPacket({ ...p, ...change })) })), { snap });

export function seeded(seed: number) {
  let a = seed * 7919 + 1;
  return () => ((a = (Math.imul(a, 1103515245) + 12345) >>> 0) >>> 8) / 2 ** 24;
}
