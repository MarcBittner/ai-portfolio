import { H, W } from "./frames";
import type { DefectType, Detection } from "./types";

type Mask = "dark" | "green" | "pale";

function classify(r: number, g: number, b: number): Mask | null {
  const lum = (r + g + b) / 3;
  if (g - r > 14 && g - b > 28) return "green";
  if (lum > 152 && r - b > 30) return "pale";
  if (lum < 68) return "dark";
  return null;
}

type Component = { mask: Mask; x0: number; y0: number; x1: number; y1: number; pixels: number; lum: number };

/** Connected components per colour mask; `reach` bridges the gaps in speckled textures. */
function components(rgb: Uint8Array): Component[] {
  const masks: (Mask | null)[] = new Array(W * H);
  for (let i = 0; i < W * H; i++) masks[i] = classify(rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]);
  const seen = new Uint8Array(W * H);
  const out: Component[] = [];
  for (let start = 0; start < W * H; start++) {
    const mask = masks[start];
    if (!mask || seen[start]) continue;
    const reach = mask === "green" ? 3 : 2;
    const c: Component = { mask, x0: W, y0: H, x1: 0, y1: 0, pixels: 0, lum: 0 };
    const stack = [start];
    seen[start] = 1;
    while (stack.length) {
      const i = stack.pop()!;
      const x = i % W;
      const y = (i - x) / W;
      c.x0 = Math.min(c.x0, x);
      c.x1 = Math.max(c.x1, x);
      c.y0 = Math.min(c.y0, y);
      c.y1 = Math.max(c.y1, y);
      c.pixels++;
      c.lum += (rgb[i * 3] + rgb[i * 3 + 1] + rgb[i * 3 + 2]) / 3;
      for (let dy = -reach; dy <= reach; dy++)
        for (let dx = -reach; dx <= reach; dx++) {
          const nx = x + dx;
          const ny = y + dy;
          if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
          const j = ny * W + nx;
          if (!seen[j] && masks[j] === mask) {
            seen[j] = 1;
            stack.push(j);
          }
        }
    }
    c.lum /= c.pixels;
    out.push(c);
  }
  return out;
}

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const round2 = (v: number) => Math.round(v * 100) / 100;

export function detect(rgb: Uint8Array): Detection[] {
  const found: Detection[] = [];
  for (const c of components(rgb)) {
    const w = c.x1 - c.x0 + 1;
    const h = c.y1 - c.y0 + 1;
    const fill = c.pixels / (w * h);
    let type: DefectType;
    let confidence: number;
    let grade: number;
    if (c.mask === "green") {
      if (c.pixels < 90) continue;
      type = "roots";
      confidence = 0.45 + fill * 0.7;
      grade = 2 + Math.floor((w * h) / 1000);
    } else if (c.mask === "pale") {
      if (c.pixels < 150) continue;
      type = "deposit";
      confidence = 0.35 + fill * 0.75;
      grade = 1 + Math.floor((w * h) / 600);
    } else if (h > H * 0.85 && w < 30) {
      type = "joint_offset";
      confidence = 0.6 + fill * 0.4;
      grade = 3 + Math.floor(w / 12);
    } else {
      if (c.pixels < 45 || w < 20) continue;
      type = "crack";
      confidence = 0.35 + (68 - c.lum) / 60 + Math.min(w, 80) / 400;
      grade = 1 + Math.floor(w / 24);
    }
    found.push({ type, x: c.x0, y: c.y0, w, h, confidence: round2(clamp(confidence, 0.3, 0.98)), grade: clamp(grade, 1, 5) });
  }
  return found.sort((a, b) => a.x - b.x);
}
