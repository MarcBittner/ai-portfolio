import { dayBy, HORIZON, mondayOf, toDay, workdays } from "./calendar";
import type { Doing, Fate, Person, Plan, Rules, Run, Step, Work } from "./types";

const FREE: Doing = { is: "free" };
export const WINDOW_DAYS = 28;

export function budgetMinutes(target: number): number {
  return WINDOW_DAYS * 24 * 60 * (1 - target / 100);
}

export function spentMinutes(rules: Rules, service: string, iso: string): number {
  const at = toDay(iso);
  let sum = 0;
  for (const o of rules.outages) {
    const age = at - toDay(o.date);
    if (o.service === service && age >= 0 && age < WINDOW_DAYS) sum += o.minutes;
  }
  return sum;
}

/** True when the service has used up its error budget on that day. */
export function frozenOn(rules: Rules, service: string, iso: string): boolean {
  const s = rules.services.find((x) => x.name === service);
  if (!s) return false;
  return spentMinutes(rules, service, iso) >= budgetMinutes(s.target) - 1e-9;
}

export function passesFreeze(w: Work): boolean {
  return w.kind === "security" || w.kind === "reliability";
}

const mondayCache = new WeakMap<string[], string[]>();
function absences(p: Person, days: string[]): (Doing | null)[] {
  let mondays = mondayCache.get(days);
  if (!mondays) mondayCache.set(days, (mondays = days.map(mondayOf)));
  return days.map((iso, d) => {
    if (p.away.some((a) => a.from <= iso && iso <= a.to)) return { is: "away" };
    if (p.onCall.includes(mondays[d])) return { is: "oncall" };
    return null;
  });
}

const absenceCache = new WeakMap<Rules, WeakMap<Person, (Doing | null)[]>>();
function absent(rules: Rules, p: Person, days: string[]) {
  let byPerson = absenceCache.get(rules);
  if (!byPerson) absenceCache.set(rules, (byPerson = new WeakMap()));
  let have = byPerson.get(p);
  if (!have) byPerson.set(p, (have = absences(p, days)));
  return have;
}

const freezeCache = new WeakMap<Rules, Map<string, boolean[]>>();
function freezes(rules: Rules, days: string[]): Map<string, boolean[]> {
  let have = freezeCache.get(rules);
  if (!have) {
    have = new Map(rules.services.map((s) => [s.name, days.map((d) => frozenOn(rules, s.name, d))]));
    freezeCache.set(rules, have);
  }
  return have;
}

/** When work merged on a day reaches the customer, and with which release. */
export function arrival(w: Work, merged: number, rules: Rules, days: string[]) {
  if (w.delivery === "cloud") return { arrives: merged, release: null };
  for (const cut of rules.cuts) {
    const day = dayBy(days, cut);
    if (day - rules.soakDays < merged) continue;
    const arrives = day + (w.delivery === "air-gapped" ? w.importDays : 0);
    return { arrives: arrives < days.length ? arrives : null, release: cut };
  }
  return { arrives: null, release: null };
}

/** The last day work can merge and still arrive by its date: worked back from the date. */
export function lastMergeDay(w: Work, rules: Rules, days: string[]): number | null {
  if (!w.due) return null;
  const due = dayBy(days, w.due);
  if (w.delivery === "cloud") return due;
  let last = -1;
  for (const cut of rules.cuts) {
    const day = dayBy(days, cut);
    if (day >= 0 && day + (w.delivery === "air-gapped" ? w.importDays : 0) <= due) last = Math.max(last, day - rules.soakDays);
  }
  return Math.max(last, -1);
}

/** Plays the plan forward one working day at a time. */
export function simulate(plan: Plan): Run {
  const { people, work, rules } = plan;
  const days = workdays(rules);
  const frozen = freezes(rules, days);
  const off = people.map((p) => absent(rules, p, days));
  const doing: Doing[][] = people.map(() => []);
  const index = new Map(people.map((p, i) => [p.id, i]));
  const owner = work.map((w) => index.get(w.owner) ?? -1);
  const write = work.map((w) => w.days);
  const review = work.map((w) => w.review);
  const merged: (number | null)[] = work.map(() => null);
  const steps: Step[][] = work.map(() => []);
  const lastApprover = work.map(() => -1);
  const position = new Map(work.map((w, i) => [w.id, i]));
  const mayApprove = work.map((w, i) => people.map((p, n) => n !== owner[i] && p.approves.includes(w.area)));
  const coaching = plan.coaching.map((c) => ({
    person: index.get(c.person) ?? -1, mentor: index.get(c.mentor) ?? -1, area: c.area, left: rules.coachingDays,
  }));
  // Work that nobody will ever be able to approve stops counting as open, so the days after it need not be played.
  const dead = work.map(() => false);
  let open = work.length;

  for (let d = 0; d < HORIZON; d++) {
    const now: (Doing | null)[] = off.map((o) => o[d]);
    if (open > 0) {
      const inReview = work.map((_, i) => merged[i] === null && write[i] === 0 && review[i] > 0);
      for (let i = 0; i < work.length; i++) {
        if (!inReview[i] || dead[i] || mayApprove[i].includes(true) || coaching.some((c) => c.area === work[i].area)) continue;
        dead[i] = true;
        open--;
      }

      const waits = work.map((w) => {
        if (!w.after) return false;
        const dep = position.get(w.after);
        return dep === undefined || merged[dep] === null || merged[dep]! >= d;
      });

      for (const c of coaching) {
        if (c.left > 0 && c.person >= 0 && c.mentor >= 0 && !now[c.person] && !now[c.mentor]) {
          now[c.person] = now[c.mentor] = { is: "coach" };
          if (--c.left === 0) {
            work.forEach((w, i) => { if (w.area === c.area && owner[i] !== c.person) mayApprove[i][c.person] = true; });
          }
        }
      }

      for (let i = 0; i < work.length; i++) {
        if (!inReview[i]) continue;
        if (waits[i]) { steps[i].push("wait-work"); continue; }
        let by = lastApprover[i];
        if (by < 0 || now[by]) by = people.findIndex((_, n) => mayApprove[i][n] && !now[n]);
        if (by < 0) { steps[i].push("wait-approver"); continue; }
        now[by] = { is: "review", item: work[i].id };
        lastApprover[i] = by;
        review[i]--;
        steps[i].push("review");
      }

      for (let i = 0; i < work.length; i++) {
        if (merged[i] !== null || inReview[i] || write[i] === 0) continue;
        if (waits[i]) { steps[i].push("wait-work"); continue; }
        if (owner[i] < 0 || now[owner[i]]) { steps[i].push("wait-owner"); continue; }
        now[owner[i]] = { is: "write", item: work[i].id };
        write[i]--;
        steps[i].push("write");
      }

      for (let i = 0; i < work.length; i++) {
        if (merged[i] !== null || write[i] > 0 || review[i] > 0) continue;
        if (waits[i]) {
          if (steps[i].length <= d) steps[i].push("wait-work");
          continue;
        }
        if (!passesFreeze(work[i]) && frozen.get(work[i].service)?.[d]) {
          if (steps[i].length <= d) steps[i].push("frozen");
          continue;
        }
        merged[i] = d;
        open--;
      }
    }
    now.forEach((n, i) => doing[i].push(n ?? FREE));
  }
  dead.forEach((is, i) => { while (is && steps[i].length < HORIZON) steps[i].push("wait-approver"); });

  const fates = new Map<string, Fate>();
  work.forEach((w, i) => {
    const m = merged[i];
    const { arrives, release } = m === null ? { arrives: null, release: null } : arrival(w, m, rules, days);
    if (m !== null && w.delivery !== "cloud") {
      const cut = release ? dayBy(days, release) : HORIZON;
      for (let d = m + 1; d <= (arrives ?? HORIZON - 1); d++) steps[i].push(d <= cut ? "wait-release" : "import");
    }
    const due = w.due ? dayBy(days, w.due) : null;
    const late = due === null ? 0 : Math.max(0, (arrives ?? HORIZON) - due);
    fates.set(w.id, {
      id: w.id, steps: steps[i], merged: m, arrives, release, lastMerge: lastMergeDay(w, rules, days), late, missed: late > 0,
    });
  });
  return { days, fates, doing: new Map(people.map((p, i) => [p.id, doing[i]])) };
}
