import type { Design, Layout } from "./types";

export interface Stub {
  net: string;
  ref: string;
  x: number;
  y1: number;
  y2: number;
}
export interface Bus {
  net: string;
  y: number;
  x1: number;
  x2: number;
}

export function kindOf(ref: string): string {
  return ref.replace(/[0-9]+$/, "");
}

export function partSize(ref: string): { w: number; h: number } {
  switch (kindOf(ref)) {
    case "U":
      return { w: 90, h: 60 };
    case "R":
      return { w: 44, h: 22 };
    default:
      return { w: 40, h: 26 };
  }
}

export function computeWires(
  design: Design,
  positions: Record<string, [number, number]>,
  buses: Layout["buses"],
): { stubs: Stub[]; buses: Bus[] } {
  const netsOf: Record<string, string[]> = {};
  for (const [net, pins] of Object.entries(design.nets)) {
    if (!(net in buses)) continue;
    for (const p of pins) {
      const list = (netsOf[p.ref] ??= []);
      if (!list.includes(net)) list.push(net);
    }
  }
  const stubs: Stub[] = [];
  for (const [ref, nets] of Object.entries(netsOf)) {
    const pos = positions[ref];
    if (!pos) continue;
    const [px, py] = pos;
    const { w, h } = partSize(ref);
    for (const up of [true, false]) {
      const group = nets
        .filter((n) => (buses[n] < py) === up)
        .sort((a, b) => buses[a] - buses[b] || a.localeCompare(b));
      group.forEach((net, i) => {
        const off = Math.max(-(w / 2 - 4), Math.min(w / 2 - 4, (i - (group.length - 1) / 2) * 16));
        stubs.push({ net, ref, x: px + off, y1: up ? py - h / 2 : py + h / 2, y2: buses[net] });
      });
    }
  }
  const out: Bus[] = [];
  for (const net of Object.keys(design.nets)) {
    if (!(net in buses)) continue;
    const xs = stubs.filter((s) => s.net === net).map((s) => s.x);
    if (!xs.length) continue;
    let x1 = Math.min(...xs);
    let x2 = Math.max(...xs);
    if (x2 - x1 < 40) {
      const mid = (x1 + x2) / 2;
      x1 = mid - 20;
      x2 = mid + 20;
    }
    out.push({ net, y: buses[net], x1, x2 });
  }
  return { stubs, buses: out };
}

export function netsTouching(design: Design, ref: string): string[] {
  return Object.entries(design.nets)
    .filter(([, pins]) => pins.some((p) => p.ref === ref))
    .map(([n]) => n);
}

export function findingNets(design: Design, finding: { ref: string; net: string }): string[] {
  if (finding.net) return [finding.net];
  if (finding.ref in design.nets) return [finding.ref];
  return netsTouching(design, finding.ref);
}
