import { parentsOf, triggers } from "./trace";
import type { Workflow } from "./types";

export interface Spot {
  column: number;
  lane: number;
}

/** Columns follow the longest way from the trigger; lanes follow the branches. */
export function layout(wf: Workflow): Map<string, Spot> {
  const column = new Map<string, number>(triggers(wf).map((n) => [n, 0]));
  const walk = (name: string, trail: string[]) => {
    for (const slot of wf.connections[name]?.main ?? []) {
      for (const { node } of slot ?? []) {
        const next = column.get(name)! + 1;
        if (trail.includes(node) || (column.get(node) ?? -1) >= next || next > wf.nodes.length) continue;
        column.set(node, next);
        walk(node, [...trail, node]);
      }
    }
  };
  triggers(wf).forEach((n) => walk(n, [n]));

  const spots = new Map<string, Spot>();
  const last = Math.max(0, ...column.values());
  for (let c = 0; c <= last; c++) {
    const here = [...column].filter(([, at]) => at === c).map(([name], i) => {
      const from = parentsOf(wf, name).filter((p) => spots.has(p.from));
      const wish = from.map((p) => {
        const open = (wf.connections[p.from].main ?? []).filter((s) => s?.length).length;
        return spots.get(p.from)!.lane + (open > 1 ? p.output - (open - 1) / 2 : 0);
      });
      return { name, wish: wish.length ? wish.reduce((a, b) => a + b, 0) / wish.length : i };
    });
    here.sort((a, b) => a.wish - b.wish);
    let floor = -Infinity;
    for (const { name, wish } of here) {
      const lane = Math.max(wish, floor);
      spots.set(name, { column: c, lane });
      floor = lane + 1;
    }
  }
  const top = Math.min(0, ...[...spots.values()].map((s) => s.lane));
  spots.forEach((s) => (s.lane -= top));
  return spots;
}
