import { notReported, type Report } from "./check";
import type { Model } from "./graph";
import type { World } from "./parse";
import { greedy, many, names, showDay, type MoreHours, type Plan } from "./plan";

export function decision(p: Plan, more: MoreHours[], check: Report | null = null): string {
  if (check && check.after.customers > p.after.customers) {
    const left = [...check.items.filter((x) => x.state !== "proven").map((x) => x.ticket.id), ...notReported(p, check).map((t) => t.id)];
    return `Report ${check.after.customers} customers within reach, not the ${p.after.customers} of the plan.${left.length ? ` Keep ${names(left)} open until the files show the work.` : " The Friday files show a route the plan did not count on."}`;
  }
  const open = many(p.after.customers, "customer");
  if (p.problem) return p.problem;
  if (p.after.customers === 0) return p.exceptions.length
    ? `After this plan no route we searched for reaches a customer. Sign ${many(p.exceptions.length, "exception")} for tickets that are due and wait.` : "After this plan no route we searched for reaches a customer, and no due ticket waits. Nothing to decide.";
  const best = [...more].sort((a, b) => a.customers - b.customers || a.extra - b.extra)[0];
  if (!best) return `Accept until next Monday that ${open} could be reached. No single team can change that with up to 40 more hours.`;
  return `Find ${best.extra} more ${best.team} ${best.extra === 1 ? "hour" : "hours"} and the number goes from ${p.after.customers} to ${best.customers}. Or accept until next Monday that ${open} could be reached.`;
}

export function briefText(w: World, m: Model, p: Plan, more: MoreHours[], check: Report | null): string {
  const total = new Set(w.stores.flatMap((s) => Object.keys(s.customers)));
  const groups = Object.assign({}, ...w.stores.map((s) => s.customers)) as Record<string, number>;
  const all = [...total].reduce((a, g) => a + groups[g], 0);
  const score = greedy(w, m, p.hours, "score");
  const lines = [
    `Security brief, week of ${showDay(p.monday)}`, "",
    "Decision needed", decision(p, more, check), "",
    "Where we stand",
    `- Today an outsider could reach the data of ${p.before.customers} of ${all} customers, over ${many(p.before.routes.length, "route")}.`,
    `- After this week's plan it is ${p.after.customers}. The same hours spent by scanner score would leave it at ${score.customers}.`,
    ...p.after.stores.map((s) => `- Still open: ${s}, through ${p.after.routes.filter((r) => r.store === s).map((r) => r.door).join(", ")}.`), "",
    "This week",
    ...(p.chosen.length ? p.chosen.map((t) => `- ${t.id} ${t.title}. ${t.owner}, ${t.hours} ${t.team} hours.`) : ["- No ticket fits in the hours given."]), "",
    "Exceptions to sign",
    ...(p.exceptions.length ? p.exceptions.map((t) => `- ${t.id} ${t.title}. ${t.late ? "Late since" : "Due"} ${showDay(t.due)}, score ${t.score}. ${t.reason} Look again next Monday.`) : ["- None."]),
  ];
  if (check) {
    const n = (s: string) => check.items.filter((x) => x.state === s);
    lines.push("", "Check of the finished work", `- ${n("proven").length} of ${check.items.length} done tickets are proven by the files. Within reach now: ${many(check.after.customers, "customer")}.`,
      ...[...n("open"), ...n("unproven")].map((x) => `- ${x.ticket.id} ${x.state === "open" ? "is not finished" : "is not proven"}. ${x.evidence}`),
      ...notReported(p, check).map((t) => `- ${t.id} was planned and is not reported done.`));
  }
  if (w.notes.length) lines.push("", "Not judged", ...w.notes.map((x) => `- ${x}`));
  return lines.join("\n") + "\n";
}
