import type { CheckResult } from "./api";

export interface Row {
  name: string;
  needsMigration: boolean;
  result: Omit<CheckResult, "modes"> & { modes: Record<string, { orders: number; broken: number; waits: number; errors: number }> };
}

export const total = (r: Row["result"], what: "orders" | "broken" | "waits" | "errors") =>
  Object.values(r.modes).reduce((n, m) => n + m[what], 0);

const share = (r: Row) => total(r.result, "waits") / Math.max(1, total(r.result, "orders"));
const percent = (r: Row) => `${Math.round(share(r) * 100)}%`;

/** Safe first, then fewest database steps, then least waiting. */
export function advise(rows: Row[], noMigration: boolean): { pick?: string; reason: string } {
  const safe = rows.filter((r) => r.result.verdict === "holds");
  if (!safe.length) return { pick: undefined, reason: "None of these versions is safe. Send it back." };
  const allowed = safe.filter((r) => !noMigration || !r.needsMigration);
  const late = safe.filter((r) => !allowed.includes(r)).map((r) => r.name);
  const out = late.length ? ` ${late.join(" and ")} ${late.length > 1 ? "hold too, but need" : "holds too, but needs"} a database change first.` : "";
  if (!allowed.length) return { pick: undefined, reason: `Nothing safe can go out without a database change: ${late.join(" and ")} ${late.length > 1 ? "need" : "needs"} one first.` };
  const [best, next] = [...allowed].sort((x, y) => x.result.steps - y.result.steps || share(x) - share(y) || Number(x.needsMigration) - Number(y.needsMigration));
  const why = !next
    ? `It holds in each order tried${late.length ? "." : ", and no other version here does."}`
    : best.result.steps < next.result.steps
      ? `It holds in each order tried and needs ${best.result.steps} steps, ${next.name} needs ${next.result.steps}.`
      : `It holds in each order tried. ${next.name} does too, with as many steps, but somebody waits in ${percent(next)} of the orders instead of ${percent(best)}.`;
  return { pick: best.name, reason: `${why}${best.needsMigration ? " It needs its database change to go out first." : ""}${out}` };
}
