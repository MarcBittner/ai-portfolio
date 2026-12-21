export const SPEED = 0.5;
export const SIZE = 64;
export const Q = 256;

export interface Input { seq: number; ax: number; ay: number }
export interface Ent { id: number; x: number; y: number; lastSeq: number; vx: number; vy: number; idle: number }

export function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const clamp = (v: number) => Math.min(SIZE - 1, Math.max(0, v));

export function spawn(id: number): Ent {
  return { id, x: 8 + (id % 6) * 8, y: 8 + Math.floor(id / 6) * 8, lastSeq: 0, vx: 0, vy: 0, idle: 0 };
}

export function move(p: { x: number; y: number }, ax: number, ay: number) {
  return { x: clamp(p.x + ax * SPEED), y: clamp(p.y + ay * SPEED) };
}

export function stepEnt(e: Ent, inp: Input | null, validate: boolean): boolean {
  let rejected = false;
  if (inp) {
    if (validate && (Math.abs(inp.ax) > 1 || Math.abs(inp.ay) > 1)) {
      rejected = true;
      e.vx = 0;
      e.vy = 0;
    } else {
      e.vx = inp.ax;
      e.vy = inp.ay;
    }
    e.lastSeq = inp.seq;
    e.idle = 0;
  } else if (++e.idle > 2) {
    e.vx = 0;
    e.vy = 0;
  }
  const n = move(e, e.vx, e.vy);
  e.x = n.x;
  e.y = n.y;
  return rejected;
}

export function checksum(ents: Ent[]): number {
  let h = 0x811c9dc5;
  const mix = (v: number) => {
    h ^= v & 0xffff;
    h = Math.imul(h, 0x01000193) >>> 0;
  };
  for (const e of ents) {
    mix(e.id);
    mix(Math.round(e.x * Q));
    mix(Math.round(e.y * Q));
    mix(e.lastSeq);
    mix(e.lastSeq >>> 16);
  }
  return h >>> 0;
}

export interface Snap { tick: number; epoch: number; ents: { id: number; x: number; y: number; lastSeq: number }[] }

export function toSnap(tick: number, epoch: number, ents: Ent[]): Snap {
  return { tick, epoch, ents: ents.map((e) => ({ id: e.id, x: e.x, y: e.y, lastSeq: e.lastSeq })) };
}

export const snapSum = (s: Snap) => checksum(s.ents as Ent[]);

const ENT_BYTES = 10;

export function encodeFull(s: Snap): Buffer {
  const b = Buffer.alloc(8 + s.ents.length * ENT_BYTES);
  b.writeUInt8(0, 0);
  b.writeUInt8(s.epoch, 1);
  b.writeUInt16BE(s.ents.length, 2);
  b.writeUInt32BE(s.tick, 4);
  s.ents.forEach((e, i) => writeEnt(b, 8 + i * ENT_BYTES, e));
  return b;
}

function writeEnt(b: Buffer, o: number, e: { id: number; x: number; y: number; lastSeq: number }) {
  b.writeUInt16BE(e.id, o);
  b.writeInt16BE(Math.round(e.x * Q), o + 2);
  b.writeInt16BE(Math.round(e.y * Q), o + 4);
  b.writeUInt32BE(e.lastSeq, o + 6);
}

function readEnt(b: Buffer, o: number) {
  return { id: b.readUInt16BE(o), x: b.readInt16BE(o + 2) / Q, y: b.readInt16BE(o + 4) / Q, lastSeq: b.readUInt32BE(o + 6) };
}

export function encodeDelta(base: Snap, cur: Snap): Buffer {
  const prev = new Map(base.ents.map((e) => [e.id, e]));
  const changed = cur.ents.filter((e) => {
    const p = prev.get(e.id);
    return !p || p.x !== e.x || p.y !== e.y || p.lastSeq !== e.lastSeq;
  });
  const b = Buffer.alloc(12 + changed.length * ENT_BYTES);
  b.writeUInt8(1, 0);
  b.writeUInt8(cur.epoch, 1);
  b.writeUInt16BE(changed.length, 2);
  b.writeUInt32BE(cur.tick, 4);
  b.writeUInt32BE(base.tick, 8);
  changed.forEach((e, i) => writeEnt(b, 12 + i * ENT_BYTES, e));
  return b;
}

export function baselineOf(b: Buffer): number | null {
  return b.readUInt8(0) === 1 ? b.readUInt32BE(8) : null;
}

export function decode(b: Buffer, base: Snap | null): Snap {
  const type = b.readUInt8(0);
  const epoch = b.readUInt8(1);
  const n = b.readUInt16BE(2);
  const tick = b.readUInt32BE(4);
  if (type === 0) {
    return { tick, epoch, ents: Array.from({ length: n }, (_, i) => readEnt(b, 8 + i * ENT_BYTES)) };
  }
  if (!base || base.tick !== b.readUInt32BE(8)) throw new Error("delta baseline missing");
  const ents = base.ents.map((e) => ({ ...e }));
  const index = new Map(ents.map((e, i) => [e.id, i]));
  for (let i = 0; i < n; i++) {
    const e = readEnt(b, 12 + i * ENT_BYTES);
    const at = index.get(e.id);
    if (at === undefined) ents.push(e);
    else ents[at] = e;
  }
  return { tick, epoch, ents };
}
