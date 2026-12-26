import { buddyFits, type Commitment, type Plan, type Start } from "./model";
import { buddyText, planTeam, whyNot, type Reason, type TeamPlan } from "./planner";
import { runTeam, slip, type Forecast } from "./team";
import { fewestSharedHours, fridayOf, mondayOf } from "./time";

export type OptionKey = "written" | "dates" | "number";

export interface StartLine {
  start: Start;
  /** Week in this option; null when no week inside the planner's reach works. */
  week: number | null;
  /** Broken rules in the plan as written; reasons for the move in the other two. */
  reasons: Reason[];
}

export interface Option {
  key: OptionKey;
  teams: Record<string, TeamPlan>;
  lines: StartLine[];
  peopleAtTarget: number;
  peopleToday: number;
  peopleWanted: number;
  /** Week of the last start, when each start has one. */
  allInWeek: number | null;
  heldMissed: string[];
  heldTotal: number;
  noBuddy: number;
  overLimit: number;
}

const here = (plan: Plan, week: number) => plan.people.filter((p) => p.leaves === null || week < p.leaves).length;

function written(plan: Plan, team: string): TeamPlan {
  const starts = plan.starts.filter((s) => s.team === team);
  return { starts, dropped: [], run: runTeam(plan, team, starts) };
}

function brokenRules(plan: Plan, team: string, found: TeamPlan, s: Start): Reason[] {
  const reasons: Reason[] = [];
  if (!s.signed && s.week < plan.rules.leadWeeks) reasons.push(...whyNot(plan, team, found.starts, s.id, s.week, false).filter((r) => r.kind === "lead"));
  if (found.run.noBuddy.includes(s.id)) reasons.push({ kind: "buddy", text: buddyText(plan, team, found.starts, found.run, s.id) });
  const w = found.run.weeks[s.week];
  if (s.role === "engineer" && w.reports > w.room)
    reasons.push({
      kind: "reports",
      text: `The team would have ${w.reports} reports in the week of ${mondayOf(plan.monday, s.week)} and settled managers for ${w.room}.`,
    });
  return reasons;
}

export function makeOption(plan: Plan, key: OptionKey, ready?: Record<string, TeamPlan>): Option {
  const teams: Record<string, TeamPlan> = {};
  const lines: StartLine[] = [];
  for (const { name } of plan.teams) {
    const found = (teams[name] = ready?.[name] ?? (key === "written" ? written(plan, name) : planTeam(plan, name, key === "dates")));
    for (const start of plan.starts.filter((s) => s.team === name)) {
      const week = found.starts.find((s) => s.id === start.id)?.week ?? null;
      const reasons =
        key === "written" ? brokenRules(plan, name, found, start)
        : week === start.week ? []
        : whyNot(plan, name, found.starts, start.id, start.week, key === "dates");
      lines.push({ start, week, reasons });
    }
  }
  const inTime = lines.filter((l) => l.week !== null && l.week <= plan.targetWeek).length;
  const held = plan.commitments.filter((c) => c.held);
  const allIn = lines.every((l) => l.week !== null);
  return {
    key,
    teams,
    lines,
    peopleAtTarget: here(plan, plan.targetWeek) + inTime,
    peopleToday: here(plan, 0),
    peopleWanted: here(plan, plan.targetWeek) + plan.starts.filter((s) => s.week <= plan.targetWeek).length,
    allInWeek: allIn ? Math.max(0, ...lines.map((l) => l.week!)) : null,
    heldMissed: held.filter((c) => slip(forecastOf(teams, c)) > 0).map((c) => c.id),
    heldTotal: held.length,
    noBuddy: Object.values(teams).reduce((n, t) => n + t.run.noBuddy.length, 0),
    overLimit: Object.values(teams).filter((t) => t.run.overWeeks > 0).length,
  };
}

export const forecastOf = (teams: Record<string, TeamPlan>, c: Commitment): Forecast => teams[c.team].run.forecasts.find((f) => f.id === c.id)!;

export interface Lever {
  id: string;
  text: string;
  button: string;
  /** People on the target date with this one change, less those without it. */
  gain: number;
  cost: string;
  change: { type: "release" | "senior" | "place" | "buddies"; id: string; place?: string };
}

export function applyLever(plan: Plan, change: Lever["change"]): Plan {
  if (change.type === "release") return { ...plan, commitments: plan.commitments.map((c) => (c.id === change.id ? { ...c, held: false } : c)) };
  if (change.type === "buddies") return { ...plan, rules: { ...plan.rules, perBuddy: plan.rules.perBuddy + 1 } };
  return {
    ...plan,
    starts: plan.starts.map((s) => (s.id !== change.id ? s : change.type === "senior" ? { ...s, level: "senior" } : { ...s, place: change.place! })),
  };
}

/** Single changes to the input, each tried by planning its team again with the held dates kept. */
export async function findLevers(
  plan: Plan,
  option: Option,
  solve: (plan: Plan, team: string, holdDates: boolean) => TeamPlan | Promise<TeamPlan> = planTeam,
): Promise<{ levers: Lever[]; price: Record<string, number> }> {
  const levers: Lever[] = [];
  const price: Record<string, number> = {};
  const { targetWeek } = plan;
  const inTime = (t: TeamPlan) => t.starts.filter((s) => s.week <= targetWeek).length;
  for (const { name } of plan.teams) {
    const found = option.teams[name];
    const now = inTime(found);
    const missing = option.lines.some((l) => l.start.team === name && (l.week === null || l.week > targetWeek) && l.start.week <= targetWeek);
    const tryOne = async (change: Lever["change"]) => {
      const next = await solve(applyLever(plan, change), name, true);
      return { next, gain: inTime(next) - now };
    };
    for (const c of plan.commitments.filter((x) => x.team === name && x.held)) {
      if (!missing) {
        price[c.id] = 0;
        continue;
      }
      const { next, gain } = await tryOne({ type: "release", id: c.id });
      price[c.id] = Math.max(0, gain);
      if (gain <= 0) continue;
      const f = next.run.forecasts.find((x) => x.id === c.id)!;
      const late = slip(f);
      levers.push({
        id: `release-${c.id}`, gain, button: "Let this date move", change: { type: "release", id: c.id },
        text: `Let “${c.name}” move`,
        cost: f.finish === null ? "It would not end within three years." : late ? `It would end ${fridayOf(plan.monday, f.finish)}, ${late} ${late === 1 ? "week" : "weeks"} late.` : "It would still end in time.",
      });
    }
    if (!missing) continue;
    const open = plan.starts.filter((s) => s.team === name && !s.signed && s.role === "engineer").sort((a, b) => a.week - b.week || (a.id < b.id ? -1 : 1));
    const seat = open.find((s) => s.level !== "senior");
    if (seat) {
      const { gain } = await tryOne({ type: "senior", id: seat.id });
      if (gain > 0)
        levers.push({ id: `senior-${seat.id}`, gain, button: "Make it senior", change: { type: "senior", id: seat.id }, text: `Hire ${seat.id} (${name}) as a senior`, cost: `A senior can be a buddy ${plan.rules.rampWeeks} weeks after starting. The seat costs more.` });
    }
    const seniors = plan.people.filter((p) => p.team === name && p.role === "engineer" && p.level === "senior" && p.leaves === null);
    const far = open.find(
      (s) => !found.starts.some((x) => x.id === s.id && x.week <= targetWeek) &&
        seniors.length > 0 && !seniors.some((m) => fewestSharedHours(m.place, s.place, plan.monday, s.week, 1) >= plan.rules.sharedHours),
    );
    if (far) {
      const place = seniors[0].place;
      const { gain } = await tryOne({ type: "place", id: far.id, place });
      if (gain > 0)
        levers.push({ id: `place-${far.id}`, gain, button: `Move it to ${place}`, change: { type: "place", id: far.id, place }, text: `Hire ${far.id} (${name}) in ${place}, not ${far.place}`, cost: `No senior there shares ${plan.rules.sharedHours} working hours with ${far.place}.` });
    }
  }
  const { perBuddy, buddyShare } = plan.rules;
  if (perBuddy < 3 && buddyFits({ perBuddy: perBuddy + 1, buddyShare }) && option.peopleAtTarget < option.peopleWanted) {
    const change = { type: "buddies" as const, id: "" };
    const next = applyLever(plan, change);
    const found = await Promise.all(plan.teams.map((t) => solve(next, t.name, true)));
    const gain = found.reduce((n, t, i) => n + inTime(t) - inTime(option.teams[plan.teams[i].name]), 0);
    if (gain > 0)
      levers.push({
        id: "two-a-buddy", gain, change, button: `Allow ${perBuddy + 1} a buddy`,
        text: `Let each buddy take ${perBuddy + 1} new people at once`,
        cost: `That is ${Math.round((perBuddy + 1) * buddyShare * 100)}% of the buddy's week. This page assumes new people learn just as fast; check that with your managers.`,
      });
  }
  levers.sort((a, b) => b.gain - a.gain || (a.id < b.id ? -1 : 1));
  return { levers, price };
}

/** What to do in the four weeks from the plan's Monday. */
export interface Monday {
  openNow: StartLine[];
  openSoon: StartLine[];
  /** Seats the written plan would open by then and this one does not. */
  wait: StartLine[];
  signedNoBuddy: StartLine[];
}

export function mondayList(plan: Plan, option: Option): Monday {
  const lead = plan.rules.leadWeeks;
  const open = option.lines.filter((l) => !l.start.signed);
  const opens = (l: StartLine) => (l.week === null ? Infinity : l.week - lead);
  return {
    openNow: open.filter((l) => opens(l) <= 0),
    openSoon: open.filter((l) => opens(l) > 0 && opens(l) <= 4),
    wait: open.filter((l) => l.start.week - lead <= 4 && opens(l) > 4),
    signedNoBuddy: option.lines.filter((l) => l.start.signed && option.teams[l.start.team].run.noBuddy.includes(l.start.id)),
  };
}
