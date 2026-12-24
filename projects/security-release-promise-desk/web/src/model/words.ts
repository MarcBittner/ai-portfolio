import type { Attempt } from "./advise";
import { dayBy, short, toDay, toIso, workdays } from "./calendar";
import { applyChange } from "./changes";
import { frozenOn } from "./simulate";
import type { Change, Doing, Fate, Plan, Run, Work } from "./types";

export const days = (n: number) => `${n} ${n === 1 ? "day" : "days"}`;
export const and = (list: string[]) => (list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`);
const week = (monday: string) => `the week of ${short(monday)}`;
export const find = (plan: Plan, id: string) => plan.work.find((w) => w.id === id) ?? plan.stopped.find((w) => w.id === id);

export function sayChange(c: Change, plan: Plan, brief = false): string {
  const title = !("id" in c) ? "" : brief ? c.id : `${c.id} (${find(plan, c.id)?.title ?? ""})`;
  switch (c.type) {
    case "first": return `Put ${title} first`;
    case "owner": return `Give ${title} to ${c.to}`;
    case "stop": return `Stop ${title}`;
    case "swap": return `Swap on-call weeks: ${c.b} takes ${week(c.weekA)}, ${c.a} takes ${week(c.weekB)}`;
    case "coach": return `${c.mentor} coaches ${c.person} until ${c.person} may approve ${c.area}`;
    case "redate": return `New date agreed for ${title}: ${short(c.due)}`;
    case "outage": return `Outage: ${c.service} down for ${c.minutes} min on ${short(c.date)}`;
    case "out": return `${c.person} is out ${c.from === c.to ? `on ${short(c.from)}` : `from ${short(c.from)} to ${short(c.to)}`}`;
  }
}

/** The price of a change, told to the person who has to ask for it. */
export function sayPrice(c: Change, plan: Plan): string {
  switch (c.type) {
    case "first": return "Everything else its owner and approver hold moves back.";
    case "owner": {
      const w = find(plan, c.id);
      const lent = plan.people.find((p) => p.id === c.to)?.team !== w?.team;
      return `Costs ${days(plan.rules.handoverDays)} of handover${lent ? " and lends a person to the other team" : ""}.`;
    }
    case "stop": {
      const w = find(plan, c.id);
      return w?.due ? `Breaks the promise to ${w.customer}. Tell them now.` : `Drops ${days((w?.days ?? 0) + (w?.review ?? 0))} of work nobody outside was promised.`;
    }
    case "swap": return "Two people have to agree to new on-call weeks.";
    case "coach": return `Costs ${days(plan.rules.coachingDays)} for both. After that the team has one more person who may approve.`;
    default: return "";
  }
}

function sayDoing(d: Doing, plan: Plan): string {
  switch (d.is) {
    case "oncall": return "on call";
    case "away": return "away";
    case "coach": return "coaching";
    case "review": return `approving ${d.item}`;
    case "write": return `writing ${d.item}`;
    case "free": return plan.work.length ? "free" : "";
  }
}

export interface Cause { text: string; count: number; person: string | null; service?: string }

/** Approvers other than the author. */
export function approversOf(plan: Plan, w: Work): string[] {
  return plan.people.filter((p) => p.id !== w.owner && (p.approves.includes(w.area)
    || plan.coaching.some((c) => c.person === p.id && c.area === w.area))).map((p) => p.id);
}

/** Why work with no second approver can never merge. */
export function sayStuck(plan: Plan, w: Work): string {
  const owner = plan.people.find((p) => p.id === w.owner);
  return owner?.approves.includes(w.area) ? `nobody except the author, ${w.owner}, may approve ${w.area}` : `nobody may approve ${w.area}`;
}

/** Every day before the merge on which nobody works on it, grouped by what stood in the way. */
export function causes(plan: Plan, run: Run, w: Work): Cause[] {
  const fate = run.fates.get(w.id)!;
  const approvers = approversOf(plan, w);
  const found = new Map<string, Cause>();
  const add = (text: string, person: string | null, service?: string) => {
    const c = found.get(text) ?? { text, count: 0, person, ...(service && { service }) };
    c.count++;
    found.set(text, c);
  };
  const until = fate.merged ?? fate.steps.length;
  fate.steps.slice(0, until).forEach((step, d) => {
    if (step === "wait-owner") add(`the owner, ${w.owner}, is ${sayDoing(run.doing.get(w.owner)![d], plan)}`, w.owner);
    else if (step === "wait-work") add(`${w.after} has to merge first`, null);
    else if (step === "frozen") add(`${w.service} has used up its error budget, so only security and reliability work may merge`, null, w.service);
    else if (step === "wait-approver") {
      if (!approvers.length) add(sayStuck(plan, w), w.owner);
      else if (approvers.length === 1) {
        const is = run.doing.get(approvers[0])![d];
        const coach = plan.people.find((p) => p.id === approvers[0])!.approves.includes(w.area) ? undefined
          : plan.coaching.find((c) => c.person === approvers[0] && c.area === w.area);
        // Approving goes before writing, so a coached person who writes, is free or is in coaching may not approve yet.
        if (coach && (is.is === "free" || is.is === "write" || is.is === "coach")) {
          add(`${coach.person} may not approve ${w.area} before ${coach.mentor} has finished coaching`, coach.mentor);
        } else add(`${approvers[0]}, the only other person who may approve ${w.area}, is ${sayDoing(is, plan)}`, approvers[0]);
      } else add(`${approvers.length === 2 ? "both" : `all ${approvers.length}`} people who may approve ${w.area} are busy or not there yet`, null);
    }
  });
  return [...found.values()].sort((a, b) => b.count - a.count);
}

/** How the way from merge to customer decides the date. */
export function sayRelease(plan: Plan, run: Run, w: Work): string {
  const f = run.fates.get(w.id)!;
  const at = (d: number) => short(run.days[d]);
  if (f.merged === null) return "It does not merge in the 14 weeks this tool looks at.";
  if (w.delivery === "cloud") return `Merges on ${at(f.merged)} and is live in the cloud the same day.`;
  if (!f.release) return `Merges on ${at(f.merged)}, after the last planned release can still take it.`;
  const home = w.delivery === "air-gapped" ? ` The customer needs ${days(w.importDays)} to import it, so it is in use on ${f.arrives === null ? "a later date" : at(f.arrives)}.` : "";
  const limit = !w.due ? "" : f.lastMerge === -1 ? " No release before the promised date can still take it."
    : f.missed ? ` To arrive in time it had to merge by ${at(f.lastMerge!)}.` : ` The last day it could merge was ${at(f.lastMerge!)}.`;
  return `Merges on ${at(f.merged)} and leaves with the ${short(f.release)} release, after at least ${days(plan.rules.soakDays)} in the cloud.${home}${limit}`;
}

export function sayStatus(run: Run, w: Work, f: Fate = run.fates.get(w.id)!): string {
  if (f.arrives === null) return "Never arrives";
  const on = short(run.days[f.arrives]);
  if (f.missed) return `${on}, ${days(f.late)} late`;
  const spare = f.lastMerge! - f.merged!;
  return `${on}, merge has ${spare === 0 ? "no day" : days(spare)} to spare`;
}

/** What moves when a set of changes is used, except the work that was stopped. */
export function moves(before: Run, plan: Plan, after: Run): { later: string[]; sooner: string[] } {
  const later: string[] = [], sooner: string[] = [];
  for (const w of plan.work) {
    const a = before.fates.get(w.id)?.arrives ?? 1e6;
    const b = after.fates.get(w.id)!.arrives ?? 1e6;
    if (a === b) continue;
    const day = (d: number, run: Run) => (d === 1e6 ? "never" : short(run.days[d]));
    (b > a ? later : sooner).push(`${w.id} ${day(a, before)} to ${day(b, after)}`);
  }
  return { later, sooner };
}

export function headline(plan: Plan, run: Run): { text: string; bad: boolean } {
  const promised = plan.work.filter((w) => w.due);
  const late = promised.filter((w) => run.fates.get(w.id)!.missed);
  const all = promised.length + plan.stopped.filter((w) => w.due).length;
  const broken = all - promised.length;
  const stopped = broken ? ` ${broken} more ${broken === 1 ? "was" : "were"} stopped.` : "";
  if (!all) return { text: "No work on this list is promised to a customer.", bad: false };
  if (!late.length) return { text: `${broken ? promised.length : "All"} ${broken ? `of ${all}` : all} promises will be kept.${stopped}`, bad: broken > 0 };
  const fixed = late.filter((w) => w.fixed).length;
  const cannot = !fixed ? "" : late.length === 1 ? ", and its date cannot move" : fixed === late.length ? ", and none of those dates can move"
    : `, and ${fixed} of those dates cannot move`;
  return { text: `${late.length} of ${all} promises will be late${cannot}.${stopped}`, bad: true };
}

/** Late promises that lose more days to a used-up error budget than to people. */
export function held(plan: Plan, run: Run): { service: string; ids: string[]; until: string | null }[] {
  return plan.rules.services.flatMap(({ name }) => {
    const ids = plan.work.filter((w) => w.due && run.fates.get(w.id)!.missed && causes(plan, run, w)[0]?.service === name).map((w) => w.id);
    return ids.length ? [{ service: name, ids, until: thaw(plan, name) }] : [];
  });
}

/** The person most late work waits for, as author or approver. */
export function bottleneck(plan: Plan, run: Run): { person: string; count: number; ids: string[]; soleFor: string[] } | null {
  const by = new Map<string, { count: number; ids: string[] }>();
  for (const w of plan.work) {
    if (!w.due || !run.fates.get(w.id)!.missed) continue;
    const why = causes(plan, run, w);
    if (why[0]?.service) continue;
    for (const c of why) {
      if (!c.person) continue;
      const b = by.get(c.person) ?? { count: 0, ids: [] };
      b.count += c.count;
      if (!b.ids.includes(w.id)) b.ids.push(w.id);
      by.set(c.person, b);
    }
  }
  const top = [...by].sort((a, b) => b[1].ids.length - a[1].ids.length || b[1].count - a[1].count)[0];
  return top ? { person: top[0], ...top[1], soleFor: soleFor(plan, top[0]) } : null;
}

export function soleFor(plan: Plan, person: string): string[] {
  const p = plan.people.find((x) => x.id === person)!;
  return p.approves.filter((area) => plan.work.some((w) => w.area === area)
    && !plan.people.some((x) => x !== p && x.approves.includes(area)) && !plan.coaching.some((c) => c.area === area));
}

/** Work whose only approver is its author. */
export function stuck(plan: Plan): Work[] {
  return plan.work.filter((w) => w.review > 0 && !approversOf(plan, w).length);
}

export const LOAD_DAYS = 20;

export interface Load { person: string; team: string; free: number; planned: number; soleFor: string[]; onCall: string[] }

/** Work in hand against the days left after on-call, absence and coaching, for the next 20 working days. */
export function loads(plan: Plan, run: Run): Load[] {
  return plan.people.map((p) => {
    const doing = run.doing.get(p.id)!;
    const free = doing.slice(0, LOAD_DAYS).filter((d) => d.is !== "oncall" && d.is !== "away" && d.is !== "coach").length;
    const own = plan.work.filter((w) => w.owner === p.id).reduce((n, w) => n + w.days, 0);
    return { person: p.id, team: p.team, free, planned: own + doing.filter((d) => d.is === "review").length, soleFor: soleFor(plan, p.id),
      onCall: p.onCall.filter((w) => toDay(w) + 4 >= toDay(plan.rules.today)) };
  });
}

/** The first day on which merges to a frozen service open again. */
export function thaw(plan: Plan, service: string): string | null {
  const from = toDay(plan.rules.today);
  if (!frozenOn(plan.rules, service, plan.rules.today)) return null;
  for (let d = from; d < from + 60; d++) if (!frozenOn(plan.rules, service, toIso(d))) return toIso(d);
  return null;
}

export function sayAttempt(plan: Plan, w: Work, t: Attempt): string {
  const all = workdays(plan.rules);
  if (t.arrives === null) return "Never arrives";
  if (!w.due) return short(all[t.arrives]);
  return t.helps ? `${short(all[t.arrives])}, in time` : `${short(all[t.arrives])}, still ${days(t.arrives - dayBy(all, w.due))} late`;
}

/** The note a manager sends on Monday: what is decided, what is promised, whom to call, what to watch. */
export function note(plan: Plan, run: Run, changes: Change[], base: Plan): string {
  const out = [`Release promises, ${short(plan.rules.today)}`, "", headline(plan, run).text, "", "DECIDED"];
  let at = base;
  const done = changes.filter((c) => {
    const next = applyChange(at, c);
    if (next) at = next;
    return next;
  });
  const news = (c: Change) => c.type === "outage" || c.type === "out";
  const decided = done.filter((c) => !news(c));
  out.push(...(decided.length ? decided.map((c) => `- ${sayChange(c, base)}`) : ["- Nothing yet."]), "");
  if (done.some(news)) out.push("HAPPENED", ...done.filter(news).map((c) => `- ${sayChange(c, base)}`), "");
  out.push("PROMISES");
  for (const w of plan.work.filter((x) => x.due)) out.push(`- ${w.customer}: ${w.title} (${w.id}). Promised ${short(w.due)}. ${run.fates.get(w.id)!.arrives === null ? "" : "Arrives "}${sayStatus(run, w)}.`);
  for (const w of plan.stopped.filter((x) => x.due)) out.push(`- ${w.customer}: ${w.title} (${w.id}). Stopped.`);
  const late = plan.work.filter((w) => run.fates.get(w.id)!.missed);
  const calls = [
    ...late.map((w) => {
      const f = run.fates.get(w.id)!;
      const when = f.arrives === null ? "No date can be offered yet." : w.fixed ? `The date cannot move. Without another way it arrives ${short(run.days[f.arrives])}.` : `Offer ${short(run.days[f.arrives])}.`;
      return `- ${w.customer} about ${w.id}. ${when}`;
    }),
    ...plan.stopped.filter((w) => w.due).map((w) => `- ${w.customer}: ${w.id} is stopped.`),
  ];
  out.push("", "CALL TODAY", ...(calls.length ? calls : ["- Nobody."]), "", "WATCH");
  const tight = plan.work.filter((w) => { const f = run.fates.get(w.id)!; return w.due && !f.missed && f.lastMerge! - f.merged! === 0; });
  const watch = [
    ...tight.map((w) => `- ${w.id} must merge on ${short(run.days[run.fates.get(w.id)!.merged!])}.`),
    ...stuck(plan).map((w) => `- ${w.id} cannot merge: ${sayStuck(plan, w)}.`),
    ...plan.rules.services.flatMap((s) => { const t = thaw(plan, s.name); return t ? [`- ${s.name}: only security and reliability work may merge until ${short(t)}.`] : []; }),
  ];
  out.push(...(watch.length ? watch : ["- Nothing."]));
  return out.join("\n");
}

