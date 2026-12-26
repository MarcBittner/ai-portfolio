import { INTERVIEW_WEEKS, LAST_START, NOTICE_WEEKS, type Plan, type Start } from "./model";
import { effort, mentorsOf, runTeam, runUnlessWorse, slip, type TeamRun } from "./team";
import { fewestSharedHours, fridayOf, mondayOf } from "./time";

export interface Reason {
  kind: "lead" | "buddy" | "reports" | "date";
  text: string;
}

export interface TeamPlan {
  starts: Start[];
  /** Open starts with no workable week inside the planner's reach. */
  dropped: Start[];
  run: TeamRun;
}

/** Search effort after which no further manager weeks or orders are tried. A count, not a clock: each machine gives the same plan. */
const ENOUGH = 4_000_000;

const weeksText = (n: number) => `${n} ${n === 1 ? "week" : "weeks"}`;

/** Start weeks in the order the planner tries them: near the wish, and before the target if the wish was. */
export function preference(plan: Plan, wish: number): number[] {
  const weeks: number[] = [];
  for (let w = plan.rules.leadWeeks; w <= Math.max(LAST_START, plan.rules.leadWeeks); w++) weeks.push(w);
  const late = (w: number) => (wish <= plan.targetWeek && w > plan.targetWeek ? 1 : 0);
  return weeks.sort((a, b) => late(a) - late(b) || Math.abs(a - wish) - Math.abs(b - wish) || a - b);
}

/** The run with these starts, or null when it breaks something that `now` keeps. */
function ifNoWorse(plan: Plan, team: string, starts: Start[], now: TeamRun, holdDates: boolean): TeamRun | null {
  const next = runUnlessWorse(plan, team, starts, now);
  return next && (!holdDates || datesKept(plan, next, now)) ? next : null;
}

function datesKept(plan: Plan, next: TeamRun, now: TeamRun): boolean {
  return next.forecasts.every((f, i) => !isHeld(plan, f.id) || slip(f) <= slip(now.forecasts[i]));
}

const isHeld = (plan: Plan, id: string) => plan.commitments.some((c) => c.id === id && c.held);

function build(plan: Plan, team: string, managers: Start[], order: Start[], signed: Start[], holdDates: boolean): TeamPlan {
  const wishes = new Map(order.map((s) => [s.id, s.week]));
  const orders = new Map(order.map((s) => [s.id, preference(plan, s.week)]));
  let starts = [...signed, ...managers];
  let run = runTeam(plan, team, starts);
  const dropped: Start[] = [];
  const place = (s: Start, others: Start[], now: TeamRun, stopAt: number | null) => {
    for (const week of orders.get(s.id)!) {
      if (week === stopAt) return null;
      const tried = [...others, { ...s, week }];
      const next = ifNoWorse(plan, team, tried, now, holdDates);
      if (next) return { starts: tried, run: next };
    }
    return null;
  };
  for (const s of order) {
    const placed = place(s, starts, run, null);
    if (placed) ({ starts, run } = placed);
    else dropped.push(s);
  }
  // Later placements can open an earlier week, so every start is offered its better weeks again.
  for (let moved = true; moved; ) {
    moved = false;
    for (const s of order) {
      const at = starts.find((x) => x.id === s.id);
      if (at && at.week === wishes.get(s.id)) continue;
      const placed = place(s, starts.filter((x) => x.id !== s.id), run, at?.week ?? null);
      if (!placed) continue;
      ({ starts, run } = placed);
      if (!at) dropped.splice(dropped.findIndex((x) => x.id === s.id), 1);
      moved = true;
    }
  }
  return { starts, dropped, run };
}

/** Lower is better, first difference decides. */
function score(plan: Plan, p: TeamPlan, holdDates: boolean, wishes: Map<string, number>): number[] {
  const late = p.run.forecasts.reduce((sum, f) => sum + (isHeld(plan, f.id) ? Math.min(slip(f), 999) : 0), 0);
  const inTime = p.starts.filter((s) => s.week <= plan.targetWeek).length;
  const moved = p.starts.reduce((sum, s) => sum + Math.abs(s.week - wishes.get(s.id)!), 0);
  const rules = [p.run.noBuddy.length, p.run.overWeeks];
  return holdDates ? [late, ...rules, -inTime, p.dropped.length, moved] : [...rules, -inTime, p.dropped.length, late, moved];
}

const better = (a: number[], b: number[]) => {
  const i = a.findIndex((x, k) => x !== b[k]);
  return i >= 0 && a[i] < b[i];
};

/** The part of the plan that decides one team's result. */
export const teamSlice = (plan: Plan, team: string): Plan => ({
  ...plan,
  teams: plan.teams.filter((t) => t.name === team),
  people: plan.people.filter((p) => p.team === team),
  starts: plan.starts.filter((s) => s.team === team),
  commitments: plan.commitments.filter((c) => c.team === team),
});

/** Finds start weeks for the team's open starts. Signed starts stay where they are. */
export function planTeam(plan: Plan, team: string, holdDates: boolean): TeamPlan {
  const all = plan.starts.filter((s) => s.team === team);
  const wishes = new Map(all.map((s) => [s.id, s.week]));
  const signed = all.filter((s) => s.signed);
  const managers = all.filter((s) => !s.signed && s.role === "manager");
  const engineers = all.filter((s) => !s.signed && s.role === "engineer").sort((a, b) => a.week - b.week || (a.id < b.id ? -1 : 1));
  const lead = plan.rules.leadWeeks;

  const first = (test: (s: Start) => boolean) => [...engineers.filter(test), ...engineers.filter((s) => !test(s))];
  const reach = new Map(
    engineers.map((s) => [
      s.id,
      mentorsOf(plan, team, signed).filter((m) => fewestSharedHours(m.place, s.place, plan.monday, Math.max(0, s.week), 1) >= plan.rules.sharedHours).length,
    ]),
  );
  const orders = [engineers, first((s) => s.level === "senior"), [...engineers].sort((a, b) => reach.get(a.id)! - reach.get(b.id)!)];

  let settings: Start[][] = [[]];
  for (const m of managers) {
    const wish = Math.max(m.week, lead);
    // Interviews for a start this far after a held date no longer take time from it.
    const clear = plan.commitments.filter((c) => c.team === team && c.held).map((c) => c.due + 1 + INTERVIEW_WEEKS + NOTICE_WEEKS);
    const options = managers.length > 3 ? [wish, lead] : [wish, lead, Math.round((wish + lead) / 2), ...clear.filter((w) => w > lead && w < wish)];
    settings = settings.flatMap((s) => [...new Set(options)].map((week) => [...s, { ...m, week }])).slice(0, 64);
  }
  effort.seats = 0;
  let best: TeamPlan | null = null;
  let bestScore: number[] = [];
  for (const setting of settings)
    for (const order of new Set(orders.map((o) => o.map((s) => s.id).join()))) {
      if (best && effort.seats > ENOUGH) break;
      const byId = new Map(engineers.map((s) => [s.id, s]));
      const found = build(plan, team, setting, order ? order.split(",").map((id) => byId.get(id)!) : [], signed, holdDates);
      const s = score(plan, found, holdDates, wishes);
      if (!best || better(s, bestScore)) [best, bestScore] = [found, s];
    }
  return settleManagers(plan, team, best!, managers, holdDates);
}

/** Puts each manager as near the wished week as the finished plan allows, so that every move has a reason. */
function settleManagers(plan: Plan, team: string, found: TeamPlan, managers: Start[], holdDates: boolean): TeamPlan {
  let { starts, run } = found;
  for (let moved = true; moved; ) {
    moved = false;
    for (const m of managers) {
      const at = starts.find((s) => s.id === m.id)!.week;
      const weeks = preference(plan, m.week);
      for (const week of weeks.slice(0, weeks.indexOf(at))) {
        const tried = starts.map((s) => (s.id === m.id ? { ...s, week } : s));
        const next = ifNoWorse(plan, team, tried, run, holdDates);
        if (!next) continue;
        [starts, run, moved] = [tried, next, true];
        break;
      }
    }
  }
  return { ...found, starts, run };
}

/** Why a start cannot be in this week while the rest of the plan stays as it is. */
export function whyNot(plan: Plan, team: string, starts: Start[], id: string, week: number, holdDates: boolean): Reason[] {
  const reasons: Reason[] = [];
  const s = starts.find((x) => x.id === id) ?? plan.starts.find((x) => x.id === id)!;
  if (!s.signed && week < plan.rules.leadWeeks)
    reasons.push({
      kind: "lead",
      text: `Hiring takes ${weeksText(plan.rules.leadWeeks)}. A seat opened today starts ${mondayOf(plan.monday, plan.rules.leadWeeks)} at the soonest.`,
    });
  const now = runTeam(plan, team, starts);
  const tried = [...starts.filter((x) => x.id !== id), { ...s, week }];
  const next = runTeam(plan, team, tried);
  if (next.noBuddy.length > now.noBuddy.length) reasons.push({ kind: "buddy", text: next.noBuddy.includes(id) ? buddyText(plan, team, tried, next, id) : displacedText(plan, tried, now, next, id) });
  if (next.overWeeks > now.overWeeks) reasons.push({ kind: "reports", text: reportsText(plan, next, now) });
  if (holdDates)
    next.forecasts.forEach((f, i) => {
      if (!isHeld(plan, f.id) || slip(f) <= slip(now.forecasts[i])) return;
      reasons.push({ kind: "date", text: lateText(plan, f) });
    });
  return reasons;
}

function lateText(plan: Plan, f: { id: string; due: number; finish: number | null }): string {
  const c = plan.commitments.find((x) => x.id === f.id)!;
  return f.finish === null
    ? `“${c.name}” would not be finished within three years.`
    : `“${c.name}”, due ${fridayOf(plan.monday, f.due)}, would end ${fridayOf(plan.monday, f.finish)}, ${weeksText(f.finish - f.due)} late.`;
}

function reportsText(plan: Plan, next: TeamRun, now: TeamRun): string {
  const from = next.weeks.findIndex((w, i) => w.reports > w.room && w.reports - w.room > now.weeks[i].reports - now.weeks[i].room);
  const w = next.weeks[from];
  const seated = w.room / plan.rules.reports;
  return seated === 0
    ? `Nobody would be managing the team in the week of ${mondayOf(plan.monday, from)}.`
    : `In the week of ${mondayOf(plan.monday, from)} there would be ${w.reports} reports for ${seated} ${seated === 1 ? "manager" : "managers"}. The limit is ${plan.rules.reports} each.`;
}

function displacedText(plan: Plan, starts: Start[], now: TeamRun, next: TeamRun, id: string): string {
  const other = starts.find((x) => next.noBuddy.includes(x.id) && !now.noBuddy.includes(x.id))!;
  return next.buddies[id]
    ? `${next.buddies[id]} could be the buddy in that week, but then ${other.id}, who starts ${mondayOf(plan.monday, other.week)}, would have none.`
    : `${other.id}, who starts ${mondayOf(plan.monday, other.week)}, would be left without a buddy.`;
}

/** Names what keeps each senior from being this person's buddy. */
export function buddyText(plan: Plan, team: string, starts: Start[], run: TeamRun, id: string): string {
  const s = starts.find((x) => x.id === id)!;
  const { buddyWeeks, sharedHours, perBuddy } = plan.rules;
  const busy: string[] = [];
  const apart: string[] = [];
  let soon = 0;
  for (const m of mentorsOf(plan, team, starts)) {
    if (m.id === id) continue;
    if (s.week < m.from) {
      soon++;
      continue;
    }
    if (s.week + buddyWeeks > m.until) {
      apart.push(`${m.id} leaves before the ${buddyWeeks} weeks are up`);
      continue;
    }
    const hours = fewestSharedHours(m.place, s.place, plan.monday, s.week, buddyWeeks);
    if (hours < sharedHours) {
      const before = fewestSharedHours(m.place, s.place, plan.monday, s.week, 1);
      apart.push(
        `${m.id} in ${m.place} shares ${hours} working hours with ${s.place}${before >= sharedHours ? " once the clocks change" : ""}, and ${sharedHours} are needed`,
      );
      continue;
    }
    const taken = starts
      .filter((x) => run.buddies[x.id] === m.id && x.week < s.week + buddyWeeks && s.week < x.week + buddyWeeks)
      .sort((a, b) => a.week - b.week);
    if (taken.length >= perBuddy)
      busy.push(`${m.id} is taken by ${taken.map((x) => x.id).join(" and ")} until ${mondayOf(plan.monday, taken[taken.length - 1].week + buddyWeeks)}`);
    else busy.push(`${m.id} is needed for another start in the same weeks`);
  }
  const parts = [...busy, ...apart];
  const rest = soon ? ` ${soon} planned senior ${soon === 1 ? "start" : "starts"} cannot be a buddy yet.` : "";
  return parts.length ? `No free buddy in the week of ${mondayOf(plan.monday, s.week)}: ${parts.join("; ")}.${rest}` : `The team has no senior engineer who could be a buddy.${rest}`;
}
