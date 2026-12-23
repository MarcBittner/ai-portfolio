import type { Hole, Spec } from "./types";

export function queryString(spec: Spec): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(spec)) if (v !== undefined && v !== "") q.set(k, String(v));
  return q.toString();
}

export function projector(holes: Hole[], width: number, height: number, pad = 34) {
  const es = holes.map((h) => h.easting), ns = holes.map((h) => h.northing);
  const west = Math.min(...es), east = Math.max(...es), south = Math.min(...ns), north = Math.max(...ns);
  const scale = Math.min((width - 2 * pad) / (east - west || 1), (height - 2 * pad) / (north - south || 1));
  const ox = (width - (east - west) * scale) / 2, oy = (height - (north - south) * scale) / 2;
  return {
    x: (e: number) => ox + (e - west) * scale,
    y: (n: number) => height - oy - (n - south) * scale,
    easting: (x: number) => Math.round(west + (x - ox) / scale),
    northing: (y: number) => Math.round(south + (height - oy - y) / scale),
  };
}

export function colour(pct: number | undefined): string {
  if (pct === undefined) return "#c4c9cf";
  if (pct >= 2) return "#8e1b10";
  if (pct >= 1) return "#d9480f";
  if (pct >= 0.5) return "#f59f00";
  return "#8ab4a0";
}
