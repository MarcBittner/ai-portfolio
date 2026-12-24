import { mondayOf, short, toDay, toIso, workdays } from "./calendar";
import type { Change, Person, Plan } from "./types";

function awayInWeek(p: Person, monday: string): boolean {
  const friday = toIso(toDay(monday) + 4);
  return p.away.some((a) => a.from <= friday && a.to >= monday);
}

const patch = <T extends { id: string }>(list: T[], id: string, make: (x: T) => T) =>
  list.map((x) => (x.id === id ? make(x) : x));

/** Returns the changed plan, or null when the change is not allowed or has nothing to act on. */
export function applyChange(plan: Plan, c: Change): Plan | null {
  switch (c.type) {
    case "first": {
      const at = plan.work.findIndex((w) => w.id === c.id);
      if (at <= 0) return null;
      return { ...plan, work: [plan.work[at], ...plan.work.filter((_, i) => i !== at)] };
    }
    case "owner": {
      const w = plan.work.find((x) => x.id === c.id);
      const to = plan.people.find((p) => p.id === c.to);
      if (!w || !to || w.owner === c.to || w.days === 0 || !to.writes.includes(w.area)) return null;
      return { ...plan, work: patch(plan.work, c.id, (x) => ({
        ...x, owner: c.to, days: x.days + plan.rules.handoverDays, handover: (x.handover ?? 0) + plan.rules.handoverDays,
      })) };
    }
    case "stop": {
      const w = plan.work.find((x) => x.id === c.id);
      if (!w || w.fixed || w.kind === "security" || plan.work.some((x) => x.after === c.id)) return null;
      return { ...plan, work: plan.work.filter((x) => x.id !== c.id), stopped: [...plan.stopped, w] };
    }
    case "swap": {
      const a = plan.people.find((p) => p.id === c.a);
      const b = plan.people.find((p) => p.id === c.b);
      if (!a || !b || a === b || a.team !== b.team || c.weekA === c.weekB) return null;
      if (!a.onCall.includes(c.weekA) || !b.onCall.includes(c.weekB)) return null;
      if (a.onCall.includes(c.weekB) || b.onCall.includes(c.weekA)) return null;
      if (awayInWeek(a, c.weekB) || awayInWeek(b, c.weekA)) return null;
      const trade = (p: Person, give: string, take: string) => ({ ...p, onCall: p.onCall.map((w) => (w === give ? take : w)) });
      return { ...plan, people: plan.people.map((p) => (p === a ? trade(p, c.weekA, c.weekB) : p === b ? trade(p, c.weekB, c.weekA) : p)) };
    }
    case "coach": {
      const person = plan.people.find((p) => p.id === c.person);
      const mentor = plan.people.find((p) => p.id === c.mentor);
      if (!person || !mentor || person === mentor) return null;
      if (!person.writes.includes(c.area) || person.approves.includes(c.area) || !mentor.approves.includes(c.area)) return null;
      if (plan.coaching.some((x) => x.person === c.person && x.area === c.area)) return null;
      return { ...plan, coaching: [...plan.coaching, { person: c.person, mentor: c.mentor, area: c.area }] };
    }
    case "redate": {
      const w = plan.work.find((x) => x.id === c.id);
      if (!w || !w.due || w.fixed) return null;
      return { ...plan, work: patch(plan.work, c.id, (x) => ({ ...x, due: c.due })) };
    }
    case "outage":
      if (!plan.rules.services.some((s) => s.name === c.service)) return null;
      return { ...plan, rules: { ...plan.rules, outages: [...plan.rules.outages, { service: c.service, date: c.date, minutes: c.minutes }] } };
    case "out":
      if (!plan.people.some((p) => p.id === c.person)) return null;
      return { ...plan, people: patch(plan.people, c.person, (p) => ({ ...p, away: [...p.away, { from: c.from, to: c.to }] })) };
  }
}

/** Applies changes in order and leaves out the ones that no longer fit. */
export function applyAll(plan: Plan, changes: Change[]): Plan {
  return changes.reduce((p, c) => applyChange(p, c) ?? p, plan);
}

/** Team weeks inside the plan where nobody, or somebody who is away, is on call. */
export function onCallGaps(plan: Plan): string[] {
  const teams = [...new Set(plan.people.map((p) => p.team))];
  const covered = plan.people.flatMap((p) => p.onCall);
  if (!covered.length) return [];
  const last = covered.reduce((a, b) => (a > b ? a : b));
  const weeks = [...new Set(workdays(plan.rules).map(mondayOf))].filter((w) => w <= last);
  const gaps: string[] = [];
  for (const team of teams) {
    for (const week of weeks) {
      const on = plan.people.filter((p) => p.team === team && p.onCall.includes(week));
      if (!on.length) gaps.push(`${team}: nobody is on call in the week of ${short(week)}.`);
      else if (on.every((p) => awayInWeek(p, week))) gaps.push(`${team}: ${on[0].id} is on call in the week of ${short(week)} but is away.`);
    }
  }
  return gaps;
}
