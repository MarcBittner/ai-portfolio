import { TASK_LABEL } from "./standards";
import { hhmm } from "./time";
import { DAYS } from "./types";
import { insideNotice, lighter, money, type Ask, type Plan, type StorePlan } from "./plan";

export const usd = (n: number) => `${Math.round(n) < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
export const hours = (n: number) => `${Number(n.toFixed(1))} h`;

export function sums(plan: Plan) {
  const add = (pick: (r: StorePlan) => number) => plan.stores.reduce((n, r) => n + pick(r), 0);
  const side = (key: "flat" | "plan") => ({
    hours: add((r) => lighter(r, r[key])),
    wages: add((r) => money(r, r[key]).wages),
    changePay: add((r) => money(r, r[key]).changePay),
    repairs: add((r) => r.extra.cost),
    loss: add((r) => money(r, r[key]).loss),
    net: add((r) => money(r, r[key]).net),
    counts: add((r) => r[key].week.skippedCounts - r.base.skippedCounts),
    shorts: add((r) => r[key].week.shortOrders - r.base.shortOrders),
    refills: add((r) => r[key].week.missedRefills - r.base.missedRefills),
    uncovered: add((r) => r[key].week.hardShort - r.base.hardShort) / 2,
  });
  return { flat: side("flat"), plan: side("plan") };
}

export function whyStop(r: StorePlan, ask: Ask): string {
  if (r.stop === "fix") return `Routine does not fit on ${r.base.brokenDays.length === 7 ? "any day" : r.base.brokenDays.map((d) => DAYS[d]).join(", ")}`;
  if (r.stop === "target") return "Not asked for more: the ask is met";
  if (r.stop === "cap") return `At the ${ask.maxSharePct}% limit for one store`;
  if (r.stop === "shifts") return "Every shift is at its shortest, or is needed to open, close or cover the floor";
  const n = r.next!;
  if (n.changePay > 0 && !n.breaks.length) return `Inside its ${r.store.noticeDays}-day notice: each hour cut still costs ${usd(n.perHour)} in change pay`;
  return `Next hour costs ${usd(n.perHour)}: ${n.breaks[0] ?? "the week gets worse"}${insideNotice(r.store, ask.daysAhead) ? ", plus change pay" : ""}`;
}

/** What the store manager is told: who works other times, when each job runs, and what is not expected. */
export function storeBrief(r: StorePlan, decided: string[] = []): string {
  const { store } = r;
  const out = [`${store.name}: hours and routine for the week`, "", `Hours: ${hours(r.base.paidHours - r.extra.hours)} now, ${hours(r.plan.week.paidHours)} in this plan.`, ""];
  if (decided.length) out.push("Decided for this store:", ...decided.map((d) => `  ${d}`), "");
  out.push("Hours given back, one person each:");
  const changes = [...r.plan.changes].sort((a, b) => a.day - b.day);
  if (!changes.length) out.push("  none");
  for (const c of changes) out.push(`  ${DAYS[c.day]}  ${hhmm(c.from[0])}-${hhmm(c.from[1])} becomes ${hhmm(c.to[0])}-${hhmm(c.to[1])}`);
  r.plan.week.days.forEach((d, i) => {
    out.push("", d.closed ? `${DAYS[i]}: closed` : `${DAYS[i]}:`);
    if (!d.closed) out.push(`  On shift: ${r.plan.shifts.filter((s) => s.day === i).map((s) => `${s.people} from ${hhmm(s.start)} to ${hhmm(s.end)}`).join(", ") || "nobody"}`);
    for (const t of d.tasks) {
      const at = t.at.flatMap((n, s) => (n ? [s] : []));
      const when = at.length ? `${hhmm(at[0])}-${hhmm(at[at.length - 1] + 1)}` : "not planned";
      out.push(`  ${when.padEnd(12)} ${TASK_LABEL[t.id]}, ${hours(t.placed / 2)}${t.placed < t.need ? ` of ${hours(t.need / 2)}. The rest is not expected of you this week` : ""}`);
    }
  });
  return out.join("\n") + "\n";
}

export function financeNote(plan: Plan, ask: Ask, repairs: { store: string; what: string }[]): string {
  const s = sums(plan);
  const added = plan.stores.reduce((n, r) => n + r.extra.hours, 0);
  const after = plan.planHours < 0 ? `The stores end ${hours(-plan.planHours)} heavier. ` : added > 0 ? "The answer is after those hours. " : "";
  const out = [
    `Ask: ${hours(ask.hours)} out of store labor. Answer: ${hours(Math.max(0, plan.planHours))}.`,
    `It saves ${usd(s.plan.wages)} in wages, less ${usd(s.plan.changePay)} change pay and ${usd(s.plan.loss)} in work left undone.`,
    ...(s.plan.repairs > 0 ? [`Repairs already made ${added > 0 ? `add ${hours(added)} and ` : ""}cost ${usd(s.plan.repairs)} in this week. ${after}Net: ${usd(s.plan.net)}.`] : []),
    `The same ask as a flat cut would lose ${usd(s.flat.loss)} in work left undone, skip ${s.flat.counts} RFID counts and leave ${hours(s.flat.uncovered)} of selling, opening or closing uncovered.`,
    "",
  ];
  for (const r of plan.stores) out.push(`${r.store.name}: ${lighter(r) > 0 ? `gives ${hours(lighter(r))}. ` : lighter(r) < 0 ? `ends ${hours(-lighter(r))} heavier after its repair. ` : "gives nothing. "}${whyStop(r, ask)}.`);
  if (repairs.length) out.push("", "First repairs:", ...repairs.map((x) => `${x.store}: ${x.what}`));
  return out.join("\n") + "\n";
}
