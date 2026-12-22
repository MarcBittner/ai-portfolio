import type { Board, Item, Role } from "./domain.js";

export interface Planned {
  id: string;
  title: string;
  points: number;
  startWeek: number;
  finishWeek: number;
  minutesAtStake: number;
  heardFrom: Role[];
  score: number;
  reason: string;
  warnings: string[];
}

export interface Commit {
  itemId: string;
  label: string;
  dueWeek: number;
  finishWeek: number;
  onTime: boolean;
}

export interface Plan {
  order: Planned[];
  commitments: Commit[];
}

const MISSION_WEIGHT = 40;

export function value(board: Board, item: Item) {
  const linked = board.observations.filter((o) => item.observationIds.includes(o.id));
  const heardFrom = [...new Set(linked.map((o) => o.role))];
  const userSteps = new Set(linked.filter((o) => o.role === "end_user").map((o) => o.stepId));
  const minutesAtStake = board.steps.filter((s) => userSteps.has(s.id)).reduce((sum, s) => sum + s.minutesPerShift, 0);
  const score = (minutesAtStake + (heardFrom.includes("mission_owner") ? MISSION_WEIGHT : 0)) / item.points;
  return { heardFrom, minutesAtStake, score };
}

/** Commitments first (with whatever they depend on), then value per point. A buyer's wish adds no value on its own. */
export function sequence(board: Board): Plan {
  const byId = new Map(board.items.map((i) => [i.id, i]));
  const due = new Map<string, number>();
  const pull = (id: string, week: number, seen: Set<string>) => {
    const item = byId.get(id);
    if (!item) return;
    if (seen.has(id)) throw new Error(`dependency cycle at ${id}`);
    due.set(id, Math.min(week, due.get(id) ?? Infinity));
    for (const dep of item.dependsOn) pull(dep, week, new Set([...seen, id]));
  };
  for (const item of board.items) if (item.commitment) pull(item.id, item.commitment.week, new Set());

  const left = new Set(byId.keys());
  const order: Planned[] = [];
  let used = 0;
  while (left.size) {
    const ready = [...left].map((id) => byId.get(id)!).filter((i) => i.dependsOn.every((d) => !left.has(d)));
    if (!ready.length) throw new Error("dependency cycle or unknown dependency");
    ready.sort(
      (a, b) =>
        (due.get(a.id) ?? Infinity) - (due.get(b.id) ?? Infinity) ||
        value(board, b).score - value(board, a).score ||
        a.id.localeCompare(b.id),
    );
    const item = ready[0]!;
    const v = value(board, item);
    const startWeek = Math.floor(used / board.pointsPerWeek) + 1;
    used += item.points;
    const committed = due.get(item.id);
    const warnings: string[] = [];
    if (!v.heardFrom.includes("end_user") && !v.heardFrom.includes("authorizing_official")) warnings.push("No end user has asked for this");
    order.push({
      id: item.id,
      title: item.title,
      points: item.points,
      startWeek,
      finishWeek: Math.ceil(used / board.pointsPerWeek),
      ...v,
      reason: committed !== undefined ? `needed for a week ${committed} commitment` : `${v.score.toFixed(1)} value per point`,
      warnings,
    });
    left.delete(item.id);
  }
  const commitments = order.flatMap((p) => {
    const c = byId.get(p.id)!.commitment;
    return c ? [{ itemId: p.id, label: c.label, dueWeek: c.week, finishWeek: p.finishWeek, onTime: p.finishWeek <= c.week }] : [];
  });
  return { order, commitments };
}
