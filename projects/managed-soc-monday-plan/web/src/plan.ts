import { cover, duties, nightDuties, nightWindow, replay } from "./replay.ts";
import type { CoverCell, Duty, NightWindow } from "./replay.ts";
import { addDays, clock, daysBetween, MINUTE, offset, toUtc } from "./time.ts";
import { HOME_ZONE, NO_CHANGE } from "./types.ts";
import type { Alert, Book, Cause, Client, Plan, Settings, Shift } from "./types.ts";

export const PER_MONTH = 52 / 12;
export const DEEP_MISS = 5;

export interface Verdict {
  alert: Alert;
  opened: number;
  picked: number;
  late: boolean;
  cause: Cause | null;
}

export interface ClientResult {
  client: Client;
  worked: number;
  late: number;
  pct: number;
  below: boolean;
  credit: number;
}

export interface Problem {
  kind: "client" | "critical" | "margin" | "hidden" | "lead";
  text: string;
}

export interface Result {
  plan: Plan;
  verdicts: Verdict[];
  clients: ClientResult[];
  late: number;
  criticalLate: number;
  causes: Record<Cause, number>;
  cover: CoverCell[][];
  /** Repeats that joined their first alert, and those that waited past the contract time because the first one did. */
  grouped: number;
  lateRepeats: number;
  hidden: Alert[];
  cost: number;
  margin: number;
  marginPct: number;
  problems: Problem[];
  passes: boolean;
}

export interface Step {
  key: "move" | "group" | "night" | "hire" | "hold";
  text: string;
  cost: number;
  lead: number;
  without: Plan;
}

export const usd = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
/** Cut, not rounded, so that 94.96% is never shown as a 95% that failed. */
export const pct = (n: number) => `${(Math.floor(n * 10 + 1e-6) / 10).toFixed(1)}%`;
export const count = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
export const hours = (minutes: number) => (minutes < 60 ? `${minutes} minutes` : count(minutes / 60, "hour"));

export const shiftCost = (s: Shift, heads = s.heads) => s.days.filter(Boolean).length * s.hours * heads * s.rate * PER_MONTH;

/** Repeats of one rule on one host or user inside the window join the first alert; `hidden` are real incidents lost that way. `joined` pairs each repeat with its first alert. */
export function groupRepeats(alerts: Alert[], g: NonNullable<Plan["group"]>): { kept: Alert[]; hidden: Alert[]; joined: [Alert, Alert][] } {
  const first = new Map<string, Alert>();
  const hidden: Alert[] = [];
  const joined: [Alert, Alert][] = [];
  const kept = alerts.filter((a) => {
    if (a.client !== g.client || a.rule !== g.rule) return true;
    const lead = first.get(a.entity);
    if (lead && a.opened - lead.opened < g.window * MINUTE) {
      if (a.incident && !lead.incident) hidden.push(a);
      joined.push([a, lead]);
      return false;
    }
    first.set(a.entity, a);
    return true;
  });
  return { kept, hidden, joined };
}

export interface NoisyRule {
  client: string;
  rule: string;
  repeats: number;
  minutes: number;
}

/** Rules whose repeats on the same host or user within the hour take the most analyst time. */
export function noisyRules(alerts: Alert[], limit = 2): NoisyRule[] {
  const pairs = new Map<string, { client: string; rule: string }>();
  for (const a of alerts) pairs.set(`${a.client}\n${a.rule}`, { client: a.client, rule: a.rule });
  return [...pairs.values()]
    .map((p) => {
      const kept = new Set(groupRepeats(alerts, { ...p, window: 60 }).kept);
      const gone = alerts.filter((a) => !kept.has(a));
      return { ...p, repeats: gone.length, minutes: gone.reduce((n, a) => n + a.minutes, 0) };
    })
    .filter((n) => n.repeats >= 10)
    .sort((a, b) => b.minutes - a.minutes)
    .slice(0, limit);
}

/** What was true for at least half of the time the contract allowed. */
function whyLate(staff: Duty[], client: Client, severity: number, opened: number, due: number): Cause {
  const near = staff.filter((d) => d.from < due && d.to > opened && !(d.onCall && (!client.usOnly || severity > 1)));
  const steps = 60;
  let nobody = 0;
  let barred = 0;
  for (let i = 0; i < steps; i++) {
    const at = opened + ((i + 0.5) / steps) * (due - opened);
    const there = near.filter((d) => d.from <= at && at < d.to);
    if (!there.length) nobody++;
    else if (client.usOnly && !there.some((d) => d.us)) barred++;
  }
  if (nobody + barred < steps / 2) return "busy";
  return nobody >= barred ? "nobody" : "us-only";
}

/** Everything about a week that does not depend on the plan. */
export class Week {
  readonly night: NightWindow | null;
  readonly noisy: NoisyRule[];
  readonly weeksAway: number;
  private readonly staff = new Map<string, Duty[]>();
  private readonly times: Map<Alert, number>;
  readonly alerts: Alert[];
  readonly book: Book;
  readonly settings: Settings;
  readonly monday: string;
  private readonly asLogged: boolean;

  /** `asLogged` replays the log's own week at the logged instants, without clients that are still to cut over. */
  constructor(book: Book, settings: Settings, monday: string, asLogged = false) {
    this.book = book;
    this.settings = settings;
    this.monday = monday;
    this.asLogged = asLogged;
    const at = (a: Alert) => (asLogged ? a.opened : toUtc(addDays(monday, Math.floor(a.wall / 1440)), a.wall % 1440, HOME_ZONE));
    this.times = new Map(book.alerts.map((a) => [a, at(a)]));
    this.alerts = [...book.alerts].sort((a, b) => this.times.get(a)! - this.times.get(b)!);
    this.night = nightWindow(book.shifts, monday);
    this.noisy = noisyRules(this.alerts);
    this.weeksAway = daysBetween(book.logWeek, monday) / 7 - 1;
  }

  private duties(plan: Plan): Duty[] {
    const shifts = this.book.shifts.flatMap((s, i) => {
      const start = s.start + (plan.move?.shift === i ? plan.move.minutes : 0);
      const heads = s.heads + (plan.hire === i ? 1 : 0);
      const key = `${i}|${start}|${heads}`;
      let known = this.staff.get(key);
      if (!known) this.staff.set(key, (known = duties([{ ...s, start, heads }], this.monday)));
      return known;
    });
    return plan.night !== "none" && this.night ? shifts.concat(nightDuties(this.night, plan.night === "on-call", this.monday)) : shifts;
  }

  steps(plan: Plan): Step[] {
    const { book, settings: s } = this;
    const out: Step[] = [];
    if (plan.move) {
      const shift = book.shifts[plan.move.shift];
      out.push({
        key: "move",
        text: `Start ${shift.name} at ${clock(shift.start + plan.move.minutes)} ${zoneName(shift.zone, this.monday)} instead of ${clock(shift.start)}`,
        cost: shift.heads * s.moveAllowance, lead: s.leadMove, without: { ...plan, move: null },
      });
    }
    if (plan.group) {
      out.push({
        key: "group",
        text: `Group repeats of "${plan.group.rule}" at ${plan.group.client} for ${hours(plan.group.window)}`,
        cost: s.tuneCost, lead: 0, without: { ...plan, group: null },
      });
    }
    if (plan.night !== "none" && this.night) {
      const { start, hours: h } = this.night;
      const span = `${clock(start)} to ${clock(start + h * 60)} ET`;
      const staffed = plan.night === "staffed";
      out.push({
        key: "night",
        text: staffed ? `Staff one US analyst each night from ${span}` : `Put one US analyst on call each night from ${span}`,
        cost: h * 7 * (staffed ? s.nightRate : s.onCallRate) * PER_MONTH,
        lead: staffed ? s.leadUsHire : s.leadOnCall, without: { ...plan, night: "none" },
      });
    }
    if (plan.hire !== null) {
      const shift = book.shifts[plan.hire];
      out.push({
        key: "hire", text: `Hire one more analyst for ${shift.name}`, cost: shiftCost(shift, 1),
        lead: shift.us ? s.leadUsHire : s.leadOtherHire, without: { ...plan, hire: null },
      });
    }
    for (const name of plan.hold) {
      const c = book.clients.find((x) => x.name === name)!;
      out.push({
        key: "hold", text: `Hold the cutover of ${name}`, cost: c.fee - c.platformCost, lead: 0,
        without: { ...plan, hold: plan.hold.filter((x) => x !== name) },
      });
    }
    return out;
  }

  cost = (plan: Plan) => this.steps(plan).reduce((n, s) => n + s.cost, 0);

  late(plan: Plan) {
    return this.steps(plan).filter((s) => s.lead > this.weeksAway);
  }

  hides(plan: Plan): Alert[] {
    return plan.group ? groupRepeats(this.alerts, plan.group).hidden : [];
  }

  evaluate(plan: Plan = NO_CHANGE): Result {
    const { book, settings: s } = this;
    const clients = book.clients.filter((c) => !(c.planned && (this.asLogged || plan.hold.includes(c.name))));
    const byName = new Map(clients.map((c) => [c.name, c]));
    const inScope = this.alerts.filter((a) => byName.has(a.client));
    const grouped = plan.group ? groupRepeats(inScope, plan.group) : { kept: inScope, hidden: [], joined: [] };
    const staff = this.duties(plan);
    const picked = replay(
      grouped.kept.map((a) => ({
        opened: this.times.get(a)!, severity: a.severity, minutes: a.minutes, usOnly: byName.get(a.client)!.usOnly,
      })),
      staff, 60 / s.queueMinutes, s.onCallDelay,
    );
    const causes: Record<Cause, number> = { nobody: 0, "us-only": 0, busy: 0 };
    let criticalLate = 0;
    const verdicts = grouped.kept.map((alert, i): Verdict => {
      const client = byName.get(alert.client)!;
      const opened = this.times.get(alert)!;
      const due = opened + client.sla[alert.severity] * MINUTE;
      const late = picked[i] > due;
      let cause: Cause | null = null;
      if (late) {
        cause = whyLate(staff, client, alert.severity, opened, due);
        causes[cause]++;
        if (alert.severity === 0) criticalLate++;
      }
      return { alert, opened, picked: picked[i], late, cause };
    });
    const reached = new Map(verdicts.map((v) => [v.alert, v.picked]));
    const lateRepeats = grouped.joined.filter(([a, lead]) =>
      reached.get(lead)! > this.times.get(a)! + byName.get(a.client)!.sla[a.severity] * MINUTE).length;
    const results = clients.map((client): ClientResult => {
      const own = verdicts.filter((v) => v.alert.client === client.name);
      const late = own.filter((v) => v.late).length;
      const share = own.length ? (100 * (own.length - late)) / own.length : 100;
      const below = share < client.target;
      const deep = share < client.target - DEEP_MISS;
      return {
        client, worked: own.length, late, pct: share, below,
        credit: below ? (client.fee * (deep ? s.deepCreditPct : s.creditPct)) / 100 : 0,
      };
    });
    const fees = clients.reduce((n, c) => n + c.fee, 0);
    // A held cutover costs its fee less its platform cost; that already shows in `fees` and `platform` below.
    const added = this.steps(plan).reduce((n, x) => n + (x.key === "hold" ? 0 : x.cost), 0);
    const platform = clients.reduce((n, c) => n + c.platformCost, 0);
    const credits = results.reduce((n, r) => n + r.credit, 0);
    const margin = fees - platform - credits - added - book.shifts.reduce((n, x) => n + shiftCost(x), 0);
    const marginPct = fees ? (100 * margin) / fees : 0;

    const problems: Problem[] = [];
    for (const r of results) {
      if (r.below) problems.push({ kind: "client", text: `${r.client.name} gets ${pct(r.pct)} in time, contract says ${r.client.target}%` });
    }
    if (criticalLate > s.criticalAllowed) {
      problems.push({ kind: "critical", text: `${count(criticalLate, "Critical alert")} picked up late` });
    }
    if (marginPct < s.marginFloor) problems.push({ kind: "margin", text: `Margin is ${pct(marginPct)}, floor is ${s.marginFloor}%` });
    if (grouped.hidden.length) {
      problems.push({ kind: "hidden", text: `Grouping would hide a confirmed incident: ${grouped.hidden.map((a) => a.id).slice(0, 3).join(", ")}` });
    }
    for (const step of this.late(plan)) {
      problems.push({ kind: "lead", text: `Not ready in time: ${lower(step.text)} needs ${count(step.lead, "week")} notice, and the week starts ${this.weeksAway ? `in ${count(this.weeksAway, "week")}` : "now"}` });
    }
    return {
      plan, verdicts, clients: results, late: verdicts.filter((v) => v.late).length, criticalLate, causes,
      cover: cover(staff, this.monday), grouped: grouped.joined.length, lateRepeats, hidden: grouped.hidden,
      cost: this.cost(plan), margin, marginPct, problems, passes: !problems.length,
    };
  }
}

/** A problem inside a sentence; a client's name keeps its capital. */
export const inline = (p: Problem) => (p.kind === "client" ? p.text : lower(p.text));
export const lower = (s: string) => s[0].toLowerCase() + s.slice(1);

/** Short clock name of a zone, "ET" at home and the site's own abbreviation elsewhere. */
export function zoneName(zone: string, date: string): string {
  if (zone === HOME_ZONE) return "ET";
  if (zone === "Asia/Kolkata" || zone === "Asia/Calcutta") return "IST";
  const part = new Intl.DateTimeFormat("en-US", { timeZone: zone, timeZoneName: "short" })
    .formatToParts(Date.parse(`${date}T12:00:00Z`)).find((p) => p.type === "timeZoneName");
  return part?.value ?? zone;
}

export interface ClockChange {
  /** First day on the new offset. */
  date: string;
  zone: string;
  /** Minutes by which the site's shifts move on the Eastern clock. */
  shift: number;
}

/** The nearest day, looking back or ahead, on which a site's distance to Eastern time changed. */
export function clockChange(shifts: Shift[], monday: string, direction: 1 | -1, maxDays: number): ClockChange | null {
  const zones = [...new Set(shifts.filter((s) => s.heads > 0).map((s) => s.zone))].filter((z) => z !== HOME_ZONE);
  const gap = (date: string, zone: string) => {
    const noon = Date.parse(`${date}T17:00:00Z`);
    return offset(noon, HOME_ZONE) - offset(noon, zone);
  };
  for (let i = 0; i < maxDays; i++) {
    const day = addDays(monday, direction * i);
    const before = addDays(day, -1);
    for (const zone of zones) {
      const shift = gap(day, zone) - gap(before, zone);
      if (shift) return { date: day, zone, shift };
    }
  }
  return null;
}

export interface Match {
  recorded: number;
  replayed: number;
  both: number;
  alerts: number;
  /** Null when the log has no pick-up times to compare with. */
  trusted: boolean | null;
}

/** Replays the week in the log as it was and compares it with the pick-up times that were recorded. */
export function checkReplay(book: Book, settings: Settings): Match {
  const result = new Week(book, settings, book.logWeek, true).evaluate();
  const sla = new Map(book.clients.map((c) => [c.name, c.sla]));
  const out: Match = { recorded: 0, replayed: 0, both: 0, alerts: 0, trusted: null };
  for (const v of result.verdicts) {
    if (v.alert.pickedUp === null) continue;
    const wasLate = v.alert.pickedUp > v.alert.opened + sla.get(v.alert.client)![v.alert.severity] * MINUTE;
    out.alerts++;
    if (wasLate) out.recorded++;
    if (v.late) out.replayed++;
    if (wasLate && v.late) out.both++;
  }
  if (out.alerts) out.trusted = out.both >= 0.8 * out.recorded && out.both >= 0.8 * out.replayed;
  return out;
}

export interface Recorded {
  worked: number;
  late: number;
  pct: number;
}

export function recorded(book: Book, client: Client): Recorded | null {
  const own = book.alerts.filter((a) => a.client === client.name && a.pickedUp !== null);
  if (!own.length) return null;
  const late = own.filter((a) => a.pickedUp! > a.opened + client.sla[a.severity] * MINUTE).length;
  return { worked: own.length, late, pct: (100 * (own.length - late)) / own.length };
}
