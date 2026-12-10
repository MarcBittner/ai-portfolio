import type { Box, DefectType } from "./types";

export const W = 720;
export const H = 120;

export type Truth = Box & { type: DefectType };
export type Frame = { rgb: Uint8Array; truth: Truth[] };

export function rng(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

type Rgb = [number, number, number];

/** A synthetic unrolled pipe wall: x runs along the pipe, y around the clock face. */
export function renderFrame(seed: number): Frame {
  const r = rng(seed);
  const rgb = new Uint8Array(W * H * 3);
  const put = (x: number, y: number, c: Rgb) => {
    x = Math.round(x);
    y = Math.round(y);
    if (x < 0 || y < 0 || x >= W || y >= H) return;
    rgb.set(c, (y * W + x) * 3);
  };
  for (let y = 0; y < H; y++)
    for (let x = 0; x < W; x++) {
      const n = (r() - 0.5) * 22 + 8 * Math.sin(x / 37) - (y > H * 0.8 ? 10 : 0);
      put(x, y, [128 + n, 112 + n, 96 + n]);
    }
  // Ordinary pipe joints and damp stains are drawn but are not defects.
  for (let x = 90; x < W; x += 120) for (let y = 0; y < H; y++) put(x, y, [100, 88, 76]);
  const blob = (cx: number, cy: number, rx: number, ry: number, colour: () => Rgb, density: number) => {
    for (let y = cy - ry; y <= cy + ry; y++)
      for (let x = cx - rx; x <= cx + rx; x++)
        if (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1 && r() < density) put(x, y, colour());
  };
  for (let i = 0; i < 2; i++) {
    const dim = r() * 16;
    blob(r() * W, r() * H, 14 + r() * 20, 8 + r() * 10, () => [100 - dim, 90 - dim, 80 - dim], 0.8);
  }

  const truth: Truth[] = [];
  const count = 1 + Math.floor(r() * 4);
  const slot = W / count;
  for (let i = 0; i < count; i++) {
    const kind = (["crack", "roots", "deposit", "joint_offset"] as const)[Math.floor(r() * 4)];
    const x0 = Math.round(i * slot + 15 + r() * Math.max(1, slot - 120));
    const faint = r() < 0.15;
    if (kind === "crack") {
      const len = 40 + Math.round(r() * 55);
      let y = 25 + r() * 60;
      let lo = y;
      let hi = y;
      const shade = faint ? 82 : 35;
      for (let x = x0; x < x0 + len; x++) {
        y = Math.min(H - 4, Math.max(3, y + (r() - 0.5) * 3.2));
        lo = Math.min(lo, y);
        hi = Math.max(hi, y);
        for (let t = 0; t < 2; t++) put(x, y + t, [shade, shade - 6, shade - 10]);
      }
      truth.push({ type: kind, x: x0, y: Math.round(lo), w: len, h: Math.round(hi - lo) + 2 });
    } else if (kind === "roots") {
      const rx = 14 + Math.round(r() * 22);
      const ry = 12 + Math.round(r() * 18);
      const cy = ry + 2 + Math.round(r() * (H * 0.55 - ry));
      blob(x0 + rx, cy, rx, ry, () => [72 + r() * 20, (faint ? 98 : 112) + r() * 24, 40 + r() * 16], faint ? 0.3 : 0.7);
      truth.push({ type: kind, x: x0, y: cy - ry, w: rx * 2, h: ry * 2 });
    } else if (kind === "deposit") {
      const rx = 18 + Math.round(r() * 30);
      const ry = 7 + Math.round(r() * 12);
      const cy = H - ry - 3;
      const lift = faint ? -28 : 0;
      blob(x0 + rx, cy, rx, ry, () => [208 + lift + r() * 18, 188 + lift + r() * 18, 142 + lift + r() * 14], 0.94);
      truth.push({ type: kind, x: x0, y: cy - ry, w: rx * 2, h: ry * 2 });
    } else {
      const wide = 7 + Math.round(r() * 8);
      for (let y = 0; y < H; y++) {
        const wobble = Math.round(Math.sin(y / 19) * 3);
        for (let x = 0; x < wide; x++) put(x0 + wobble + x, y, [30 + r() * 14, 24 + r() * 12, 20 + r() * 10]);
      }
      truth.push({ type: kind, x: x0 - 3, y: 0, w: wide + 6, h: H });
    }
  }
  // Look-alikes a camera really sees: they are not in the labels, so the detector can be fooled.
  if (r() < 0.22) blob(r() * W, 20 + r() * 60, 16 + r() * 8, 4 + r() * 3, () => [52 + r() * 10, 46 + r() * 10, 42 + r() * 8], 0.85);
  if (r() < 0.14) blob(r() * W, 15 + r() * 30, 14 + r() * 10, 6 + r() * 4, () => [196 + r() * 20, 178 + r() * 20, 140 + r() * 12], 0.8);
  if (r() < 0.12) blob(r() * W, 30 + r() * 60, 14 + r() * 8, 8 + r() * 5, () => [78 + r() * 14, 108 + r() * 18, 48 + r() * 12], 0.45);
  return { rgb, truth };
}
