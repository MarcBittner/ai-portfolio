export interface Der {
  tag: number;
  /** Whole element including its header, as signatures and lookups need it. */
  raw: Uint8Array;
  body: Uint8Array;
}

export function readDer(bytes: Uint8Array, at = 0): Der {
  const tag = bytes[at];
  const first = bytes[at + 1];
  if (tag === undefined || first === undefined) throw new Error("signature data ends early");
  let length = first;
  let start = at + 2;
  if (first & 0x80) {
    const count = first & 0x7f;
    if (count === 0 || count > 4) throw new Error("signature data uses a length this reader does not know");
    length = 0;
    for (let i = 0; i < count; i++) length = length * 256 + (bytes[start + i] ?? 0);
    start += count;
  }
  if (start + length > bytes.length) throw new Error("signature data ends early");
  return { tag, raw: bytes.subarray(at, start + length), body: bytes.subarray(start, start + length) };
}

export function children(node: Der): Der[] {
  const out: Der[] = [];
  for (let at = 0; at < node.body.length; ) {
    const child = readDer(node.body, at);
    out.push(child);
    at += child.raw.length;
  }
  return out;
}

export function child(node: Der, index: number): Der {
  const found = children(node)[index];
  if (!found) throw new Error("signature data has an unexpected shape");
  return found;
}

export function oid(node: Der): string {
  const parts: number[] = [];
  let value = 0;
  for (const byte of node.body) {
    value = value * 128 + (byte & 0x7f);
    if (!(byte & 0x80)) {
      if (parts.length) parts.push(value);
      else parts.push(Math.min(2, Math.floor(value / 40)), value - 40 * Math.min(2, Math.floor(value / 40)));
      value = 0;
    }
  }
  return parts.join(".");
}

export function text(node: Der): string {
  return new TextDecoder(node.tag === 0x1e ? "utf-16be" : "utf-8").decode(node.body);
}

export function time(node: Der): Date {
  const s = text(node);
  const full = node.tag === 0x17 ? (Number(s.slice(0, 2)) < 50 ? "20" : "19") + s : s;
  const m = /^(\d{4})(\d\d)(\d\d)(\d\d)(\d\d)(\d\d)?/.exec(full);
  if (!m) throw new Error("signature data has an unreadable date");
  return new Date(Date.UTC(+m[1]!, +m[2]! - 1, +m[3]!, +m[4]!, +m[5]!, +(m[6] ?? 0)));
}

export const equal = (a: Uint8Array, b: Uint8Array) => a.length === b.length && a.every((v, i) => v === b[i]);
