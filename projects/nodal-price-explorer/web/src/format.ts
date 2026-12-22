import type { NodePrice } from "./api";

export type SortKey = "code" | "lmp" | "day_ahead" | "gap" | "congestion";

export const money = (v: number) => `${v < 0 ? "-" : ""}$${Math.abs(v).toFixed(2)}`;
export const signed = (v: number) => `${v > 0 ? "+" : ""}${money(v)}`;
export const clock = (iso: string) =>
  `${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][+iso.slice(5, 7) - 1]} ${+iso.slice(8, 10)}, ${iso.slice(11, 16)}`;

/** Blue below zero, grey near zero, red above; full strength at `full`. */
export function heat(value: number, full: number): string {
  const t = Math.max(-1, Math.min(1, value / full));
  const to = t < 0 ? [37, 99, 235] : [220, 38, 38];
  const mix = [203, 213, 225].map((c, i) => Math.round(c + (to[i] - c) * Math.abs(t)));
  return `rgb(${mix.join(",")})`;
}

export function visible(nodes: NodePrice[], zone: string, text: string, sort: SortKey): NodePrice[] {
  const q = text.trim().toUpperCase();
  return nodes
    .filter((n) => (zone === "All" || n.zone === zone) && n.code.includes(q))
    .sort((a, b) => (sort === "code" ? a.code.localeCompare(b.code) : Math.abs(b[sort]) - Math.abs(a[sort])));
}
