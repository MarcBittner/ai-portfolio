import { addDays, addWorkdays, showDate } from "./dates";
import {
  bestValue, costPer, daysLeft, evaluate, explainLane, forecast, laneForecast, laneWindow, movable, options, room, waitCost,
} from "./engine";
import type { Campaign, Lane, Option, Plan, Portfolio, Rules, Work } from "./types";

export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const unit = (n: number) => (n === Infinity ? "no results" : `$${n.toFixed(2)}`);
export const count = (n: number) => Math.round(n).toLocaleString("en-US");
/** A miss never rounds up to 100%. */
export const percent = (n: number, target: number) => Math.min(Math.round((n / target) * 100), n < target - 1e-6 ? 99 : Infinity);
export const hours = (n: number) => `${Math.round(n * 10) / 10} h`;
const days = (n: number) => `${n} ${n === 1 ? "day" : "days"}`;

const workName: Record<Work, string> = { Paid: "paid", Creator: "creators", Content: "original content", Community: "community posts" };
export const laneName = (l: Lane) => `${l.platform} ${workName[l.work]}`;
const nameIn = (c: Campaign, id: string) => laneName(c.lanes.find((l) => l.id === id)!);
const list = (items: string[]) => items.join(items.length > 2 ? ", " : " and ").replace(/, ([^,]*)$/, items.length > 2 ? " and $1" : ", $1");

export type Kind = "act" | "stop" | "fine" | "late" | "wait" | "worth" | "none" | "hours" | "over";
export interface Decision { kind: Kind; text: string; lastDay: string | null }

const moveText = (c: Campaign, o: Option) =>
  list(o.moves.map((m) => `${money(m.amount)} from ${nameIn(c, m.from)} to ${nameIn(c, m.to)}`));

/** The decision for one campaign, in the words a director would be given. */
export function decide(c: Campaign, o: Option, p: Portfolio): Decision {
  const { rules, callDate } = p;
  if (!daysLeft(c, callDate)) return { kind: "over", lastDay: null, text: `The date has passed. It reached ${percent(o.forecast, c.target)}% of its goal.` };
  const stops = o.stop.length ? `Stop ${list(o.stop.map((id) => nameIn(c, id)))}.` : "";
  if (o.open.length) {
    const lastDay = o.open.map((id) => laneWindow(c, c.lanes.find((l) => l.id === id)!, rules, callDate).lastDay).sort()[0];
    return { kind: "act", lastDay, text: `Move ${moveText(c, o)}.${stops && ` ${stops}`}` };
  }
  const best = c.lanes.map((l) => ({ l, value: evaluate(c, rules, callDate, [l.id], []).value })).sort((a, b) => b.value - a.value)[0];
  const lastDay = best?.value > 0 ? laneWindow(c, best.l, rules, callDate).lastDay : null;
  if (stops) return { kind: "stop", lastDay, text: `${stops} Frees ${hours(o.freedHours)}, and it still lands at ${percent(o.after, c.target)}%.` };
  if (o.forecast >= c.target) return { kind: "fine", lastDay: null, text: `Leave it alone. It lands at ${percent(o.forecast, c.target)}%.` };
  if (!lastDay) {
    const left = daysLeft(c, callDate);
    const closed = c.lanes.filter((l) => l.work !== "Community").every((l) => laneWindow(c, l, rules, callDate).liveDays < rules.minLiveDays);
    return closed
      ? { kind: "late", lastDay, text: `Too late to change: with ${days(left)} left, no new work would be live long enough. Tell the client now.` }
      : { kind: "none", lastDay, text: "No move helps: no lane with room is cheap enough to be worth the switch." };
  }
  if (options(c, rules, callDate).every((x) => x.score <= 0)) {
    return { kind: "worth", lastDay, text: "Leave it: the best fix is worth less than the team hours it takes." };
  }
  const wait = waitCost(c, rules, callDate);
  return wait < 0.02 * bestValue(c, rules, callDate, 0)
    ? { kind: "wait", lastDay, text: "Leave it until next Monday. The same fix is still open then, and this week's hours go to campaigns that cannot wait." }
    : { kind: "hours", lastDay, text: `Not reached: the hours close more elsewhere. Waiting a week gives up ${money(wait)}.` };
}

export function headline(p: Portfolio, plan: Plan) {
  const missing = p.campaigns.filter((c) => forecast(c, p.callDate) < c.target);
  const kinds = p.campaigns.map((c) => decide(c, plan.choices[c.id], p).kind);
  return {
    total: p.campaigns.length,
    missing: missing.length,
    reportedGreen: missing.filter((c) => c.status === "green").length,
    rescued: kinds.filter((k) => k === "act").length,
    tooLate: kinds.filter((k) => k === "late").length,
    waitCost: Math.round(p.campaigns.reduce((s, c) => s + waitCost(c, p.rules, p.callDate), 0)),
  };
}

export function laneReason(c: Campaign, id: string, p: Portfolio, chosen: Option) {
  const { rules, callDate } = p;
  const lane = c.lanes.find((l) => l.id === id)!;
  const why = explainLane(c, id, rules, callDate, chosen);
  const name = laneName(lane);
  const setup = lane.work === "Community" ? 0 : rules.work[lane.work].hours;
  const text = {
    opened: `Gets ${money(why.into)}. Live ${showDate(why.live)}, takes ${setup} h of team time.`,
    source: `Gives ${money(why.out)}. At ${unit(costPer(c, lane))} each it is the dearer place for the money.`,
    stopped: `Stops. Frees ${hours(lane.weeklyHours)} this week and gives up about ${count(laneForecast(c, lane, callDate))} ${c.goal}.`,
    unpaid: lane.mustKeep ? "Stays: the client insists on it." : `Stays. Takes ${hours(lane.weeklyHours)} a week.`,
    met: "No change needed: the campaign lands on target.",
    late: `Too late: ${name} would go live ${showDate(why.live)}, ${days(why.liveDays)} before the date. It needs at least ${days(rules.minLiveDays)}.`,
    unproven: "Too few results in the last two weeks to trust its cost.",
    full: "Already takes all the money it can at this cost.",
    dear: movable(c, lane, callDate) > 0 || room(c, lane, rules, callDate) > 0
      ? `Stays as it is: no money can move here from a lane at least ${Math.round(rules.minSaving * 100)}% dearer.` : "Stays as it is.",
    worth: `Would close ${money(why.alone.value)}, less than its ${setup} h are worth.`,
    unneeded: "Not needed: the lanes chosen already do this for fewer hours or less money.",
    hours: `Could close ${money(why.alone.value)}, but its ${setup} h do more on other campaigns this week.`,
  }[why.code];
  return { ...why, text };
}

/** Where the campaign could land if the client took 0 to 3 working days longer to approve. */
export const slowerApproval = (c: Campaign, rules: Rules, callDate: string) => [0, 1, 2, 3].map((extra) => {
  const slower = { ...c, approvalDays: c.approvalDays + extra };
  const { after } = evaluate(slower, rules, callDate, c.lanes.map((l) => l.id), []);
  return { extra, after: (after / c.target) * 100 };
});

export interface Approved { portfolio: Portfolio; choices: Record<string, Option> }

/** What moved since the plan was approved, and why. */
export function changes(approved: Approved, p: Portfolio, plan: Plan, pins: Record<string, string> = {}) {
  const old = approved.portfolio;
  const rows: { id: string; name: string; was: string; now: string; because: string }[] = [];
  let approvedNow = 0;
  for (const before of old.campaigns) {
    const c = p.campaigns.find((x) => x.id === before.id);
    const o = approved.choices[before.id];
    const was = decide(before, o, old).text;
    if (!c) {
      rows.push({ id: before.id, name: before.name, was, now: "No longer on the sheet.", because: "The campaign was removed." });
      continue;
    }
    const known = (ids: string[]) => ids.filter((id) => c.lanes.some((l) => l.id === id));
    const same = evaluate(c, p.rules, p.callDate, known(o.open), known(o.stop));
    approvedNow += same.value;
    const next = plan.choices[c.id];
    if (JSON.stringify([o.key, o.moves.map((m) => [m.from, m.to, m.amount])]) === JSON.stringify([next.key, next.moves.map((m) => [m.from, m.to, m.amount])])) continue;

    if (pins[c.id] === next.key) {
      rows.push({ id: c.id, name: c.name, was, now: decide(c, next, p).text, because: "You chose this yourself." });
      continue;
    }
    const why: string[] = [];
    for (const id of o.open.filter((x) => !next.open.includes(x))) {
      why.push(known([id]).length ? laneReason(c, id, p, next).text : "The lane was removed.");
    }
    for (const id of next.open.filter((x) => !o.open.includes(x))) {
      const prior = before.lanes.some((l) => l.id === id) ? explainLane(before, id, old.rules, old.callDate, o).code : "";
      why.push(prior === "hours" || prior === "unneeded"
        ? `There are team hours for ${nameIn(c, id)} now.` : `${nameIn(c, id)} is now the best use of the hours.`);
    }
    if (next.stop.some((x) => !o.stop.includes(x))) why.push("Its hours are needed elsewhere.");
    if (o.stop.some((x) => !next.stop.includes(x))) why.push("Its hours are no longer needed elsewhere.");
    if (!why.length) why.push("The dates or numbers changed how much money can still move.");
    rows.push({ id: c.id, name: c.name, was, now: decide(c, next, p).text, because: why.join(" ") });
  }
  for (const c of p.campaigns.filter((x) => !old.campaigns.some((b) => b.id === x.id))) {
    rows.push({ id: c.id, name: c.name, was: "Not on the sheet.", now: decide(c, plan.choices[c.id], p).text, because: "New campaign." });
  }
  return { rows, approvedThen: Object.values(approved.choices).reduce((s, o) => s + o.value, 0), approvedNow, replanned: plan.value };
}

export function clientNote(c: Campaign, o: Option, p: Portfolio): string {
  const { rules, callDate } = p;
  const d = decide(c, o, p);
  const behind = o.forecast < c.target;
  if (d.kind === "over") {
    return `Subject: ${c.name}: where we finished\n\nThe campaign reached ${count(o.forecast)} of ${count(c.target)} (${percent(o.forecast, c.target)}%) ${c.goal} by ${showDate(c.release)}.${behind ? " We would like to use our next call to go through what we learned." : ""}`;
  }
  const v = c.viewsTrend;
  const views = v === 0 ? "Views are flat week on week" : `Views are ${v > 0 ? "up" : "down"} ${Math.abs(v)}% week on week`;
  const turn = behind === v > 0 ? "but" : "and";
  const lines = [
    `Subject: ${c.name}: ${d.kind === "act" ? `one decision we need by ${showDate(addWorkdays(callDate, c.approvalDays))}` : "where we stand this week"}`, "",
    `${views}, ${turn} the number we agreed on is ${c.goal}. At today's pace we finish at ${count(o.forecast)} of ${count(c.target)} (${percent(o.forecast, c.target)}%) on ${showDate(c.release)}.`, "",
  ];
  if (d.kind === "act") {
    const costs = [...new Set(o.moves.flatMap((m) => [m.to, m.from]))].map((id) => {
      const lane = c.lanes.find((l) => l.id === id)!;
      return `${laneName(lane)} ${unit(costPer(c, lane))}`;
    });
    const live = o.open.map((id) => laneWindow(c, c.lanes.find((l) => l.id === id)!, rules, callDate).live).sort().at(-1)!;
    lines.push(
      `We recommend moving ${moveText(c, o)}. Cost per result over the last two weeks: ${list(costs)}. No new budget is needed, and money already booked stays where it is.`, "",
      `That takes the forecast to ${count(o.after)} (${percent(o.after, c.target)}%)${o.after < c.target - 0.5 ? ", still short of the target. We would rather agree on that now than explain it afterwards" : ""}.`, "",
      `Please approve by ${showDate(addWorkdays(callDate, c.approvalDays))} so that everything is live by ${showDate(live)}. After ${showDate(addWorkdays(d.lastDay!, c.approvalDays))} it is too late for this plan.`,
    );
  } else if (!behind) {
    lines.push("We recommend no change to the budget and need nothing from you this week.");
  } else if (d.kind === "late") {
    lines.push("It is too late for new work to go live in time to change this. We recommend letting the booked work run and using our next call to agree what a good result looks like from here.");
  } else if (d.kind === "worth") {
    lines.push("The changes still open would move this only a little, so we do not recommend one. We would like to use our next call to talk about the target or the budget.");
  } else if (d.lastDay && d.lastDay < addDays(callDate, 7)) {
    lines.push(`One change would still help, but it has to start by ${showDate(d.lastDay)} and our team has no free hours for it yet. We will tell you by then whether we can do it.`);
  } else if (d.lastDay) {
    lines.push(`There is still time to change this. We will bring a recommendation next week; the last day to act on it is ${showDate(d.lastDay)}.`);
  } else {
    lines.push("Moving money between the current lanes would not improve this. We would like to use our next call to talk about the target or the budget.");
  }
  if (o.stop.length) {
    const stops = list(o.stop.map((id) => nameIn(c, id)));
    lines.push("", o.open.length
      ? `We are also ending the ${stops}. The new forecast already allows for that.`
      : `We are ending the ${stops}. Without them we still expect ${percent(o.after, c.target)}%.`);
  }
  return lines.join("\n");
}

export function teamBrief(p: Portfolio, plan: Plan): string {
  const parts = [`Campaign call sheet, ${showDate(p.callDate)}`];
  for (const t of plan.teams) {
    parts.push("", t.name);
    for (const c of p.campaigns.filter((x) => x.team === t.name)) {
      const d = decide(c, plan.choices[c.id], p);
      parts.push(`- ${c.name}: ${d.text}${d.kind === "act" && d.lastDay ? ` Decide by ${showDate(d.lastDay)}.` : ""}`);
    }
    if (t.lends) parts.push(`- Lend ${hours(t.lends)} to other teams.`);
    if (t.borrows) parts.push(`- Borrow ${hours(t.borrows)} of useful time from other teams.`);
  }
  return parts.join("\n");
}
