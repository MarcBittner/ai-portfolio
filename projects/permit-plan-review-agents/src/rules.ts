import { Agent, Check, Door, Finding, Rect, Revision, Room, Verdict } from "./types";
import { createHash } from "node:crypto";

export const TOLERANCE = 0.02;
export const TRAVEL_MAX_FT = 60;
export const EXIT_LOAD = 49;
const FACTOR: Record<Room["use"], number> = { business: 150, assembly: 7, storage: 300, restroom: 0, corridor: 0, industrial: 100 };

export interface RuleInfo { clause: string; agent: Agent; sheet: string; title: string }
export const RULES: Record<string, RuleInfo> = {
  "Z-1": { clause: "SMC 12.04.020 front setback, 20 ft minimum", agent: "zoning", sheet: "A-001 site plan", title: "Front setback" },
  "Z-2": { clause: "SMC 12.04.030 side setback, 5 ft minimum", agent: "zoning", sheet: "A-001 site plan", title: "Side setback" },
  "Z-3": { clause: "SMC 12.04.040 rear setback, 15 ft minimum", agent: "zoning", sheet: "A-001 site plan", title: "Rear setback" },
  "Z-4": { clause: "SMC 12.05.010 building height, 35 ft maximum", agent: "zoning", sheet: "A-201 elevations", title: "Building height" },
  "Z-5": { clause: "SMC 12.05.020 lot coverage, 40% maximum", agent: "zoning", sheet: "A-001 site plan", title: "Lot coverage" },
  "E-1": { clause: "SMC 14.10.030 exit door clear width, 36 in minimum", agent: "egress", sheet: "A-101 floor plan", title: "Exit door width" },
  "E-2": { clause: "SMC 14.10.040 corridor width, 44 in minimum", agent: "egress", sheet: "A-101 floor plan", title: "Corridor width" },
  "E-3": { clause: "SMC 14.10.050 travel distance to an exit, 60 ft maximum", agent: "egress", sheet: "A-101 floor plan", title: "Travel distance" },
  "E-4": { clause: "SMC 14.10.060 rooms over 49 occupants need access to two exits", agent: "egress", sheet: "A-101 floor plan", title: "Number of exits" },
  "A-1": { clause: "SMC 15.02.010 door clear width on an accessible route, 32 in minimum", agent: "accessibility", sheet: "A-101 floor plan", title: "Door clear width" },
  "A-2": { clause: "SMC 15.02.020 restroom turning space, 60 in minimum", agent: "accessibility", sheet: "A-102 restroom detail", title: "Turning space" },
  "A-3": { clause: "SMC 15.02.030 ramp slope, 1:12 (0.0833) maximum", agent: "accessibility", sheet: "A-001 site plan", title: "Entrance ramp slope" },
};

export function judge(measured: number, required: number, op: "min" | "max"): Verdict {
  const ok = op === "min" ? measured >= required : measured <= required;
  if (ok) return "pass";
  const gap = op === "min" ? (required - measured) / required : (measured - required) / required;
  return gap <= TOLERANCE ? "judgment" : "violation";
}

const mk = (rule: string, element: string, measured: number, required: number, unit: string, op: "min" | "max"): Check =>
  ({ rule, element, measured: unit === "slope" ? Math.round(measured * 10000) / 10000 : Math.round(measured * 10) / 10, required, unit, op, verdict: judge(measured, required, op) });

export function setbacks(lot: Rect, b: Rect) {
  return { front: b.y - lot.y, rear: lot.y + lot.h - (b.y + b.h), west: b.x - lot.x, east: lot.x + lot.w - (b.x + b.w) };
}

const mid = (d: Door) => ({ x: d.x, y: d.y });
const centroid = (r: Rect) => ({ x: r.x + r.w / 2, y: r.y + r.h / 2 });
const dist = (p: { x: number; y: number }, q: { x: number; y: number }) => Math.hypot(p.x - q.x, p.y - q.y);
export const OUTSIDE = "outside";

/** Shortest walk from a room's centre to any exit door; rooms are convex rectangles, so a straight line between two doors of one room stays inside it. */
export function travelFt(rev: Revision, start: Room): number {
  const exits = rev.doors.filter((d) => d.a === OUTSIDE || d.b === OUTSIDE);
  const doorsOf = (room: string) => rev.doors.filter((d) => d.a === room || d.b === room);
  const best = new Map<string, number>();
  const queue: { id: string; d: number }[] = [];
  for (const d of doorsOf(start.id)) { const g = dist(centroid(start), mid(d)); best.set(d.id, g); queue.push({ id: d.id, d: g }); }
  let result = Infinity;
  while (queue.length) {
    queue.sort((p, q) => p.d - q.d);
    const cur = queue.shift()!;
    if (cur.d > (best.get(cur.id) ?? Infinity)) continue;
    const door = rev.doors.find((d) => d.id === cur.id)!;
    if (exits.includes(door)) { result = Math.min(result, cur.d); continue; }
    for (const room of [door.a, door.b]) {
      for (const next of doorsOf(room)) {
        if (next.id === door.id) continue;
        const g = cur.d + dist(mid(door), mid(next));
        if (g < (best.get(next.id) ?? Infinity)) { best.set(next.id, g); queue.push({ id: next.id, d: g }); }
      }
    }
  }
  return result;
}

export function reachableExits(rev: Revision, start: string): number {
  const seen = new Set([start]);
  const exits = new Set<string>();
  const todo = [start];
  while (todo.length) {
    const room = todo.pop()!;
    for (const d of rev.doors) {
      if (d.a !== room && d.b !== room) continue;
      const other = d.a === room ? d.b : d.a;
      if (other === OUTSIDE) exits.add(d.id);
      else if (!seen.has(other)) { seen.add(other); todo.push(other); }
    }
  }
  return exits.size;
}

export function occupantLoad(r: Room): number { return FACTOR[r.use] ? Math.ceil((r.w * r.h) / FACTOR[r.use]) : 0; }

export function zoningChecks(rev: Revision): Check[] {
  const s = setbacks(rev.lot, rev.building);
  return [
    mk("Z-1", "building", s.front, 20, "ft", "min"),
    mk("Z-2", "building west side", s.west, 5, "ft", "min"),
    mk("Z-2", "building east side", s.east, 5, "ft", "min"),
    mk("Z-3", "building", s.rear, 15, "ft", "min"),
    mk("Z-4", "building", rev.heightFt, 35, "ft", "max"),
    mk("Z-5", "lot", (rev.building.w * rev.building.h) / (rev.lot.w * rev.lot.h) * 100, 40, "%", "max"),
  ];
}

export function egressChecks(rev: Revision): Check[] {
  const out: Check[] = [];
  for (const d of rev.doors.filter((x) => x.a === OUTSIDE || x.b === OUTSIDE)) out.push(mk("E-1", d.id, d.clearIn, 36, "in", "min"));
  for (const r of rev.rooms.filter((x) => x.use === "corridor")) out.push(mk("E-2", r.id, Math.min(r.w, r.h) * 12, 44, "in", "min"));
  for (const r of rev.rooms.filter((x) => x.use !== "corridor")) {
    out.push(mk("E-3", r.id, travelFt(rev, r), TRAVEL_MAX_FT, "ft", "max"));
    if (occupantLoad(r) > EXIT_LOAD) {
      out.push(mk("E-4", r.id, reachableExits(rev, r.id), 2, "exits", "min"));
    }
  }
  return out;
}

export function accessibilityChecks(rev: Revision): Check[] {
  const out: Check[] = rev.doors.map((d) => mk("A-1", d.id, d.clearIn, 32, "in", "min"));
  for (const r of rev.rooms.filter((x) => x.turningIn !== undefined)) out.push(mk("A-2", r.id, r.turningIn!, 60, "in", "min"));
  for (const ramp of rev.ramps) out.push(mk("A-3", ramp.id, ramp.riseIn / (ramp.runFt * 12), 1 / 12, "slope", "max"));
  return out;
}

export const AGENT_CHECKS: Record<Agent, (rev: Revision) => Check[]> = { zoning: zoningChecks, egress: egressChecks, accessibility: accessibilityChecks };

export const findingId = (rule: string, element: string) => createHash("sha1").update(`${rule}|${element}`).digest("hex").slice(0, 8);

const fmt = (n: number, unit: string) => (unit === "slope" ? `1:${+(1 / n).toFixed(1)}` : `${n}${unit === "%" ? "%" : unit === "exits" ? "" : " " + unit}`);

export function toFinding(c: Check): Finding {
  const info = RULES[c.rule];
  const word = c.op === "min" ? "below the minimum of" : "over the maximum of";
  const text = `${info.title}, ${c.element}: ${fmt(c.measured, c.unit)} is ${word} ${fmt(c.required, c.unit)}`;
  return { ...c, id: findingId(c.rule, c.element), agent: info.agent, clause: info.clause, sheet: info.sheet, text };
}

export function runAgent(agent: Agent, rev: Revision): Finding[] {
  return AGENT_CHECKS[agent](rev).filter((c) => c.verdict !== "pass").map(toFinding);
}
