import { idx, type Volume } from "./volume.js";

export type Plane = "axial" | "coronal" | "sagittal" | "radial";

export const PLANES: readonly Plane[] = ["axial", "coronal", "sagittal", "radial"];

export interface Slice {
  plane: Plane;
  index: number;
  width: number;
  height: number;
  data: Uint8Array;
}

export function sliceCount(plane: Plane, n: number): number {
  return plane === "radial" ? 180 : n;
}

export function getSlice(vol: Volume, plane: Plane, index: number): Slice {
  const n = vol.n;
  const max = sliceCount(plane, n) - 1;
  const i = Math.max(0, Math.min(max, Math.round(index)));
  const data = new Uint8Array(n * n);
  const c = (n - 1) / 2;
  for (let v = 0; v < n; v++) {
    for (let u = 0; u < n; u++) {
      let value = 0;
      if (plane === "axial") value = vol.data[idx(n, u, v, i)] ?? 0;
      else if (plane === "coronal") value = vol.data[idx(n, u, i, v)] ?? 0;
      else if (plane === "sagittal") value = vol.data[idx(n, i, u, v)] ?? 0;
      else {
        const t = (i * Math.PI) / 180;
        const cos = Math.round(Math.cos(t) * 1e9) / 1e9;
        const sin = Math.round(Math.sin(t) * 1e9) / 1e9;
        const x = Math.round(c + (u - c) * cos);
        const y = Math.round(c + (u - c) * sin);
        value = vol.data[idx(n, x, y, v)] ?? 0;
      }
      data[u + n * v] = value;
    }
  }
  return { plane, index: i, width: n, height: n, data };
}

export class SliceCache {
  private readonly store = new Map<string, Slice>();
  hits = 0;
  misses = 0;

  constructor(private readonly capacity = 64) {}

  get(vol: Volume, plane: Plane, index: number): Slice {
    const key = `${plane}:${Math.round(index)}`;
    const hit = this.store.get(key);
    if (hit) {
      this.hits++;
      this.store.delete(key);
      this.store.set(key, hit);
      return hit;
    }
    this.misses++;
    const s = getSlice(vol, plane, index);
    this.store.set(key, s);
    if (this.store.size > this.capacity) {
      const oldest = this.store.keys().next().value;
      if (oldest !== undefined) this.store.delete(oldest);
    }
    return s;
  }

  clear(): void {
    this.store.clear();
    this.hits = 0;
    this.misses = 0;
  }
}
