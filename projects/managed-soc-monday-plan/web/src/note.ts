import { list } from "./find.ts";
import type { Stress } from "./find.ts";
import { clockChange, count, inline, lower, pct, recorded, usd, Week, zoneName } from "./plan.ts";
import type { Match, Result } from "./plan.ts";
import { addDays, clock, daysBetween, mondayOf, sayDate } from "./time.ts";
import type { Book, Client, Plan } from "./types.ts";

/** Hours of the day, Eastern, in which at least one day of the week has nobody on the desk. */
export function emptyHours(result: Result): number[] {
  return Array.from({ length: 24 }, (_, h) => h).filter((h) => result.cover.some((day) => day[h].us + day[h].other === 0));
}

export function sayHours(hours: number[]): string {
  const runs: [number, number][] = [];
  for (const h of hours) {
    const last = runs.at(-1);
    if (last && last[1] === h) last[1] = h + 1;
    else runs.push([h, h + 1]);
  }
  return list(runs.map(([a, b]) => `${clock(a * 60)} to ${b === 24 ? "24:00" : clock(b * 60)}`));
}

/** Names the clock change that opened an empty hour, when the same roster had none in the week before it. */
export function clockCause(week: Week, now: Result): string | null {
  const empty = emptyHours(now);
  if (!empty.length) return null;
  const change = clockChange(week.book.shifts, week.monday, -1, 84);
  if (!change) return null;
  const before = new Week(week.book, week.settings, addDays(mondayOf(addDays(change.date, -1)), -7)).evaluate(now.plan);
  const fresh = empty.filter((h) => !emptyHours(before).includes(h));
  if (!fresh.length) return null;
  const moved = Math.abs(change.shift) / 60;
  return `The clocks changed on ${sayDate(change.date)}. Shifts that run on ${zoneName(change.zone, week.monday)} now start ${count(moved, "hour")} ` +
    `${change.shift < 0 ? "earlier" : "later"} on the Eastern clock, and ${sayHours(fresh)} ET is left with nobody on shift.`;
}

export interface Expiry {
  date: string;
  text: string;
}

/** What the next clock change does to a plan that passes now. */
export function planExpiry(week: Week, now: Result): Expiry | null {
  if (!now.passes) return null;
  const change = clockChange(week.book.shifts, addDays(week.monday, 7), 1, 280);
  if (!change) return null;
  const from = mondayOf(addDays(change.date, 6));
  const then = new Week(week.book, week.settings, from);
  const after = then.evaluate(now.plan);
  const when = `The clocks change again on ${sayDate(change.date, true)}.`;
  if (after.passes) return { date: change.date, text: `${when} This plan still holds in the week after.` };
  const undone = now.plan.move && then.evaluate({ ...now.plan, move: null }).passes;
  const breaks = emptyHours(after).length ? `the plan leaves ${sayHours(emptyHours(after))} ET with nobody on shift` : `the plan fails: ${inline(after.problems[0])}`;
  return { date: change.date, text: `${when} From then on ${breaks}. ${undone ? "Put the shift back to its old start that week." : "Plan that week again."}` };
}

/** Clients to call: below contract on the recorded week, earliest renewal first. */
export function callFirst(book: Book): { client: Client; pct: number }[] {
  return book.clients
    .flatMap((client) => {
      const r = recorded(book, client);
      return r && r.pct < client.target ? [{ client, pct: r.pct }] : [];
    })
    .sort((a, b) => (a.client.renewal || "9999").localeCompare(b.client.renewal || "9999"));
}

/** Monthly fee of live clients below contract last week whose renewal falls within 90 days of the planned week. */
export function renewalAtRisk(book: Book, monday: string): number {
  return callFirst(book)
    .filter(({ client: c }) => c.renewal && daysBetween(monday, c.renewal) >= 0 && daysBetween(monday, c.renewal) <= 90)
    .reduce((n, { client }) => n + client.fee, 0);
}

export const standing = (r: Result) => {
  const below = r.clients.filter((c) => c.below).length;
  return `${below} of ${count(r.clients.length, "client")} below contract, ${count(r.late, "alert")} late, ${r.criticalLate} of them Critical`;
};

export const planName = (week: Week, plan: Plan) => list(week.steps(plan).map((s) => lower(s.text)));

interface NoteParts {
  week: Week;
  now: Result;
  chosen: Result;
  usual: { label: string; result: Result }[];
  stress: Stress | null;
  match: Match;
}

export function mondayNote({ week, now, chosen, usual, stress, match }: NoteParts): string {
  const steps = week.steps(chosen.plan);
  const out = [`Managed SOC, week of ${sayDate(week.monday, true)}`, "", `If nothing changes: ${standing(now)}.`];
  const why = clockCause(week, now);
  if (why) out.push(why);
  out.push("");
  if (!steps.length) out.push("No change is chosen yet.");
  else {
    out.push(chosen.passes ? "Decision:" : "Proposed, but it does not meet every contract yet:");
    for (const s of steps) out.push(`- ${s.text}. ${usd(s.cost)} a month, ${s.lead ? `${count(s.lead, "week")} notice` : "can start now"}.`);
    out.push(`Result: ${standing(chosen)}.`);
    if (!chosen.passes) out.push(`Open: ${chosen.problems.map((p) => p.text).join("; ")}.`);
    out.push(`Cost ${usd(chosen.cost)} a month. Margin after service credits goes from ${pct(now.marginPct)} to ${pct(chosen.marginPct)}.`);
    if (stress) out.push(`The plan held in ${stress.holds} of ${stress.runs} replays with alert times and handling times varied.`);
    const expiry = planExpiry(week, chosen);
    if (expiry) out.push(expiry.text);
  }
  const failing = usual.filter((u) => u.result.clients.some((c) => c.below) || u.result.criticalLate > week.settings.criticalAllowed);
  if (failing.length) out.push("", "Not enough on its own:", ...failing.map((u) => `- ${u.label}: ${standing(u.result)}, ${usd(u.result.cost)} a month.`));
  const calls = callFirst(week.book);
  if (calls.length) {
    out.push("", "Call this week, earliest renewal first:");
    for (const c of calls) out.push(`- ${c.client.name}: ${pct(c.pct)} in time last week, contract ${c.client.target}%${c.client.renewal ? `, renews ${sayDate(c.client.renewal, true)}` : ""}.`);
  }
  out.push("", match.trusted === null ? "The log has no pick-up times, so the replay is not checked."
    : `Replay check: ${match.recorded} alerts were recorded late last week, the replay finds ${match.both} of them and ${match.replayed - match.both} others.${match.trusted ? "" : " That is too far apart to decide on."}`);
  return out.join("\n");
}
