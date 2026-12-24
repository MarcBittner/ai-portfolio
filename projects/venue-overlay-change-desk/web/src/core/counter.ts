import { evaluate, num, withRequest } from "./evaluate";
import type { CheckId, Item, Op, Project } from "./types";

export type Counter =
  | { found: true; ops: Op[]; dx: number; dy: number; scale: number; tried: number }
  | { found: false; reason: string; tried: number; blockers: { check: CheckId; count: number }[] };

const STEP = 5;
const SCALES = [1, 0.9, 0.8, 0.7, 0.6, 0.5];

/** New items shrink as a whole. An extension shrinks back toward what is already on the plan. A camera platform gets lower, because its size is set by the camera. */
function resize(op: Op, plan: Item[], s: number): Op {
  if (op.action === "remove" || s === 1) return op;
  if (op.action === "add") {
    const i = op.item;
    if (i.kind === "camera") return { action: "add", item: { ...i, h: Math.round(i.h * s * 2) / 2 } };
    return { action: "add", item: { ...i, w: Math.max(1, Math.round(i.w * s)), d: Math.max(1, Math.round(i.d * s)) } };
  }
  const was = plan.find((i) => i.id === op.id);
  if (!was) return op;
  const to = { ...op.to };
  for (const k of ["x", "y", "w", "d", "h"] as const) if (to[k] !== undefined) to[k] = Math.round(was[k] + (to[k]! - was[k]) * s);
  return { ...op, to };
}

function shift(op: Op, plan: Item[], dx: number, dy: number): Op {
  if (op.action === "remove" || (!dx && !dy)) return op;
  if (op.action === "add") return op.item.kind === "gate" ? op : { action: "add", item: { ...op.item, x: op.item.x + dx, y: op.item.y + dy } };
  const was = plan.find((i) => i.id === op.id);
  if (!was || was.kind === "gate" || was.kind === "field") return op;
  return { ...op, to: { ...op.to, x: (op.to.x ?? was.x) + dx, y: (op.to.y ?? was.y) + dy } };
}

/** Full size first, nearest place first, then 10% smaller at a time. The first version that passes every check with the others in place wins. */
export function counterOffer(p: Project, id: string, others: string[], reach = 60): Counter {
  const r = p.requests.find((q) => q.id === id);
  const kindOf = (op: Op) => (op.action === "add" ? op.item.kind : p.plan.find((i) => i.id === op.id)?.kind);
  const movable = r?.ops.filter((op) => op.action !== "remove" && !["gate", "field", undefined].includes(kindOf(op))) ?? [];
  if (!r || !movable.length) return { found: false, tried: 0, blockers: [], reason: "This request has nothing that can be moved or made smaller." };
  const offsets: [number, number][] = [];
  for (let dx = -reach; dx <= reach; dx += STEP) for (let dy = -reach; dy <= reach; dy += STEP) if (Math.hypot(dx, dy) <= reach) offsets.push([dx, dy]);
  offsets.sort((a, b) => Math.hypot(...a) - Math.hypot(...b));
  const scales = movable.every((op) => kindOf(op) === "generator") ? [1] : SCALES;
  const tally = new Map<CheckId, number>();
  let tried = 0;
  for (const scale of scales) {
    const sized = r.ops.map((op) => resize(op, p.plan, scale));
    for (const [dx, dy] of offsets) {
      const ops = sized.map((op) => shift(op, p.plan, dx, dy));
      const res = evaluate(withRequest(p, id, ops), [...others, id], { stopAtFirst: true });
      tried++;
      if (res.ok) return { found: true, ops, dx, dy, scale, tried };
      const c = res.checks.find((k) => !k.ok)!.id;
      tally.set(c, (tally.get(c) ?? 0) + 1);
    }
  }
  return {
    found: false, tried, reason: `No position within ${reach} ft passes, even at half the size.`,
    blockers: [...tally].map(([check, count]) => ({ check, count })).sort((a, b) => b.count - a.count),
  };
}

/** What changed between two versions of a request, in words. */
export function sayChange(plan: Item[], before: Op[], after: Op[]): string {
  const said: string[] = [];
  const full = (op: Op): Item | undefined => (op.action === "add" ? op.item : op.action === "change" ? { ...plan.find((i) => i.id === op.id)!, ...op.to } : undefined);
  before.forEach((op, n) => {
    const a = full(op), z = after[n] && full(after[n]);
    if (!a || !z) return;
    const dx = num(Math.abs(z.x - a.x)), dy = num(Math.abs(z.y - a.y));
    const move = [z.x !== a.x && `${dx} ft ${z.x > a.x ? "east" : "west"}`, z.y !== a.y && `${dy} ft ${z.y > a.y ? "south" : "north"}`].filter(Boolean).join(" and ");
    const parts = [
      move && `move ${move}`,
      (z.w !== a.w || z.d !== a.d) && `make it ${num(z.w)} x ${num(z.d)} ft, not ${num(a.w)} x ${num(a.d)}`,
      z.h !== a.h && `${z.h < a.h ? "lower" : "raise"} it from ${num(a.h)} to ${num(z.h)} ft`,
    ].filter(Boolean);
    if (parts.length) said.push(`${a.name}: ${parts.join(", ")}.`);
  });
  return said.join(" ");
}

export const shiftOps = (plan: Item[], ops: Op[], dx: number, dy: number) => ops.map((op) => shift(op, plan, dx, dy));
