import { evaluate, NO_REPAIR, openings, type Claim, type Plan, type Result, type Settings, type Status, type Student } from "./engine";

export const CLAIM_NAME: Record<Claim["id"], string> = { main: "Main result", learners: "English learner result", version: "Version claim", contrast: "Comparison claim" };
export const STATUS_NAME: Record<Status, string> = { stands: "Stands", limits: "With limits", lost: "Lost" };
const VALUE: Record<Status, number> = { stands: 2, limits: 1, lost: 0 };
const RATING = { full: 2, limited: 1, fails: 0 };

export interface Item { key: string; label: string; cost: number; loss: string }
export interface Advice { plan: Plan; result: Result; items: Item[]; next: { extra: number; gain: string } | null; tried: number }

/** Main claim first, then all claims together, then the rating. Cost only breaks a tie. */
const worth = (r: Result) => [VALUE[r.claims[0].status], r.claims.reduce((a, c) => a + VALUE[c.status], 0), RATING[r.rating]];
function better(a: Result, b: Result): number {
  const x = worth(a), y = worth(b);
  for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return x[i] - y[i];
  return 0;
}

const money = (v: number) => `$${v.toLocaleString("en-US")}`;
const many = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

function changes(from: Result, to: Result, verb: string): string {
  const moved = from.claims.flatMap((c, i) => {
    const d = to.claims[i];
    return (verb === "rises" ? VALUE[d.status] > VALUE[c.status] : VALUE[d.status] < VALUE[c.status])
      ? [`${CLAIM_NAME[c.id]} ${verb} from “${STATUS_NAME[c.status]}” to “${STATUS_NAME[d.status]}”`] : [];
  });
  if (!moved.length && RATING[to.rating] !== RATING[from.rating]) return `the evidence rating ${verb}`;
  return moved.join(", ") || "no claim changes";
}

/** Tries each repair plan that leaves no school out. Leaving schools out is never advised: it picks schools by what they did. */
export function bestPlan(rows: Student[], s: Settings): Advice {
  const open = openings(rows, s);
  const tries: { plan: Plan; result: Result }[] = [];
  // Up to 12 lost schools each count is tried; above that an even spread, and the pick is then trimmed one by one.
  const steps = (n: number) => [...new Set(Array.from({ length: Math.min(n, 12) + 1 }, (_, i, k = Math.min(n, 12)) => (k ? Math.round((i * n) / k) : 0)))];
  for (const winBackTool of steps(open.leftTool))
    for (const winBackComparison of steps(open.leftComparison))
      for (const lowUse of open.lowUse.length ? (["leave", "coach"] as const) : (["leave"] as const))
        for (const records of [false, true])
          for (const version of ["run", "hold", "split"] as const) {
            const plan: Plan = { winBackTool, winBackComparison, lowUse, chatbotSchools: "keep", records, version };
            tries.push({ plan, result: evaluate(rows, s, plan) });
          }
  const pick = (list: typeof tries) => list.reduce((a, b) => {
    const d = better(b.result, a.result);
    return d > 0 || (d === 0 && b.result.cost < a.result.cost) ? b : a;
  });
  let { plan, result } = pick(tries.filter((t) => t.result.cost <= s.budget));
  for (const key of ["winBackTool", "winBackComparison"] as const)
    while (plan[key] > 0) {
      const fewer = { ...plan, [key]: plan[key] - 1 }, r = evaluate(rows, s, fewer);
      if (better(r, result) < 0) break;
      [plan, result] = [fewer, r];
    }

  const items: Item[] = [];
  const add = (key: string, label: string, cost: number, without: Partial<Plan>, lead: string) =>
    items.push({ key, label, cost, loss: `${lead}, ${changes(result, evaluate(rows, s, { ...plan, ...without }), "drops")}.` });
  if (plan.winBackTool) add("tool", `Test students in ${many(plan.winBackTool, "tool school")} that left`, plan.winBackTool * s.costWinBack, { winBackTool: plan.winBackTool - 1 }, "With one fewer");
  if (plan.winBackComparison) add("comparison", `Test students in ${many(plan.winBackComparison, "comparison school")} that left`, plan.winBackComparison * s.costWinBack, { winBackComparison: plan.winBackComparison - 1 }, "With one fewer");
  if (plan.records) add("records", `Get earlier state test scores from ${many(open.districts, "district")}`, result.costs.records, { records: false }, "Without them");
  if (plan.lowUse === "coach") add("coach", `Coach teachers in ${many(open.lowUse.length, "low-use school")}`, result.costs.coach, { lowUse: "leave" }, "Without it");
  if (plan.version !== "run") add("version", plan.version === "hold" ? "Hold tool schools on the named version" : "Split tool schools between versions", result.costs.version, { version: "run" }, "Without it");

  const more = tries.filter((t) => better(t.result, result) > 0);
  let next: Advice["next"] = null;
  if (more.length) {
    const t = more.reduce((a, b) => (b.result.cost < a.result.cost ? b : a));
    next = { extra: t.result.cost - s.budget, gain: changes(result, t.result, "rises") };
  }
  return { plan, result, items, next, tried: tries.length };
}

export function planLines(plan: Plan, r: Result, rows: Student[], s: Settings): string[] {
  const open = openings(rows, s), out: string[] = [];
  const back = Math.min(plan.winBackTool, open.leftTool) + Math.min(plan.winBackComparison, open.leftComparison);
  if (back) out.push(`Test students in ${many(back, "school")} that left the study (${money(r.costs.winBack)}).`);
  if (plan.records) out.push(`Get earlier state test scores from ${many(open.districts, "district")} (${money(r.costs.records)}).`);
  if (plan.lowUse === "coach" && open.lowUse.length) out.push(`Coach teachers in ${many(open.lowUse.length, "low-use school")} (${money(r.costs.coach)}).`);
  if (plan.version === "hold") out.push(`Ask the vendor to hold tool schools on the named version (${money(r.costs.version)}).`);
  if (plan.version === "split") out.push(`Split tool schools at random between the two versions (${money(r.costs.version)}).`);
  if (r.droppedSchools) out.push(`Leave ${many(r.droppedSchools, "school")} out of the analysis ($0).`);
  return out;
}
export { money, many, NO_REPAIR };
