import type { Choice, Move, Plan, Site, Skill } from "./types";

const DAY = 86_400_000;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function applyMove(plan: Plan, move: Pick<Move, "kind" | "target">): Plan {
  if (move.kind === "pause") {
    return { ...plan, work: plan.work.map((w) => (w.name === move.target ? { ...w, paused: true } : w)) };
  }
  if (move.kind === "lift") {
    return { ...plan, environments: plan.environments.map((e) => (e.name === move.target ? { ...e, freeze_lifted: true } : e)) };
  }
  const [site, skill] = move.target.split(":") as [Site, Skill];
  return { ...plan, extra: [...plan.extra, { site, skill }] };
}

export function addWeeks(plan: Plan, name: string, weeks: number): Plan {
  return { ...plan, environments: plan.environments.map((e) => (e.name === name ? { ...e, weeks: e.weeks + weeks } : e)) };
}

export function reorder(plan: Plan, name: string, step: -1 | 1): Plan {
  const list = [...plan.environments];
  const from = list.findIndex((e) => e.name === name);
  const to = from + step;
  if (to < 0 || to >= list.length) return plan;
  [list[from], list[to]] = [list[to], list[from]];
  return { ...plan, environments: list };
}

/** The client leaves the list, its real duration joins the history, and its AWS cost becomes part of the base bill. */
export function recordOff(plan: Plan, name: string, planned: number, actual: number): Plan {
  const gone = plan.environments.find((e) => e.name === name);
  if (!gone || plan.environments.length === 1) return plan;
  return {
    ...plan,
    environments: plan.environments.filter((e) => e !== gone).map((e) => (e.after === name ? { ...e, after: "" } : e)),
    finished: [...plan.finished, { name, planned, actual }],
    aws: { ...plan.aws, baseline_monthly: plan.aws.baseline_monthly + gone.aws_monthly },
  };
}

export function money(amount: number): string {
  const sign = amount < 0 ? "-" : "";
  const size = Math.abs(amount);
  if (size >= 999_500) return `${sign}$${(Math.floor(size / 1e4 + 0.5) / 100).toFixed(2)}M`;
  return size >= 1000 ? `${sign}$${Math.floor(size / 1e3 + 0.5)}k` : `${sign}$${Math.floor(size + 0.5)}`;
}

/** Rounds the way the server does. Next to a limit it shows decimals, so that 5.3 over a limit of 5 does not read as 5. */
export function chance(share: number, limit?: number): string {
  const n = Number((share * 100).toFixed(6));
  if (n > 0 && n < 0.5) return "under 1 of 100";
  if (n >= 99.5 && n < 100) return "over 99 of 100";
  const whole = Math.floor(n + 0.5);
  return `${limit !== undefined && whole > limit !== n > limit ? n : whole} of 100`;
}

export const toDay = (iso: string) => Math.round(Date.parse(`${iso}T00:00:00Z`) / DAY);

export function dateText(iso: string | null): string {
  if (!iso) return "not within 3 years";
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}

export function monthTicks(from: number, to: number): { day: number; label: string }[] {
  const ticks = [];
  const d = new Date(from * DAY);
  d.setUTCDate(1);
  for (d.setUTCMonth(d.getUTCMonth() + 1); d.getTime() / DAY < to; d.setUTCMonth(d.getUTCMonth() + 1)) {
    const month = d.getUTCMonth();
    if (to - from > 500 && month % 3) continue;
    ticks.push({ day: d.getTime() / DAY, label: month === 0 ? `Jan ${d.getUTCFullYear()}` : MONTHS[month] });
  }
  return ticks;
}

export function answer(choice: Choice | null, plan: Plan): string {
  if (choice === "notice") return "Send notice. Leave when the term ends.";
  if (choice === "extend") return `Send notice, and buy the ${plan.hosting.extension_months}-month extension.`;
  if (choice === "renew") return "Do not send notice. Let it renew.";
  return "No answer is safe yet. Change the plan first.";
}
