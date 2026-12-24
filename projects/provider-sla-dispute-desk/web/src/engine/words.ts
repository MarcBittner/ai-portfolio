import { explainClock } from "./clock";
import type { ProviderReview, TicketReview } from "./review";
import type { Contract, RuleId } from "./types";

export const RULES: Record<RuleId, { name: string; ours: string; theirs: string }> = {
  missing: {
    name: "Left out of their report",
    ours: "Every ticket they resolved in the month counts.",
    theirs: "The ticket was out of scope or closed under another number.",
  },
  "not-countable": {
    name: "Not theirs to count",
    ours: "Only a ticket their team resolved in the month counts.",
    theirs: "They did the work, even if another team closed it.",
  },
  arithmetic: {
    name: "Their figure does not match the history",
    ours: "The clock follows from the ticket history.",
    theirs: "Their own tool shows other times.",
  },
  handoff: {
    name: "Clock restarted when the ticket came back",
    ours: "All time in their queues adds up.",
    theirs: "The ticket was not theirs, so its return is new work.",
  },
  reopen: {
    name: "Clock restarted on reopening",
    ours: "A ticket reopened inside the window was not resolved.",
    theirs: "It was a new fault.",
  },
  downgrade: {
    name: "Priority lowered by the provider",
    ours: "Only the customer may lower a priority.",
    theirs: "The impact was lower than first reported.",
  },
  "hold-reason": {
    name: "Hold reason the contract does not accept",
    ours: "Only the listed reasons pause the clock. Waiting for their own supplier is their time.",
    theirs: "The delay was outside their control.",
  },
  "hold-not-asked": {
    name: "On hold for the caller, who was never asked",
    ours: "The pause starts with a question to the caller.",
    theirs: "They asked by phone or chat.",
  },
  "hold-after-reply": {
    name: "Still on hold after the caller replied",
    ours: "The pause ends when the caller answers.",
    theirs: "The answer was not complete.",
  },
};

export function duration(minutes: number): string {
  const m = Math.round(Math.abs(minutes));
  const h = Math.floor(m / 60);
  const rest = m % 60;
  return h && rest ? `${h} h ${rest} min` : h ? `${h} h` : `${rest} min`;
}

export function money(amount: number, currency: string): string {
  const whole = Number.isInteger(amount);
  return new Intl.NumberFormat("en-US", { style: "currency", currency, minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: 2 }).format(amount);
}

/** One decimal, rounded down, so 89.96 % never reads as a passed 90 %. */
export const percent = (p: number | null) => (p === null ? "no tickets" : `${(Math.floor(p * 10 + 1e-9) / 10).toFixed(1)} %`);

export function when(at: number, tz: string): string {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("en-GB", { timeZone: tz, weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
      .formatToParts(at)
      .map((x) => [x.type, x.value]),
  );
  return `${p.weekday} ${p.day} ${p.month} ${p.hour}:${p.minute}`;
}

export function dayName(date: string): string {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", weekday: "short", day: "numeric", month: "short" })
      .formatToParts(Date.parse(date + "T00:00:00Z"))
      .map((x) => [x.type, x.value]),
  );
  return `${p.weekday} ${p.day} ${p.month}`;
}

export const monthName = (month: string) =>
  new Intl.DateTimeFormat("en-US", { timeZone: "UTC", month: "long", year: "numeric" }).format(Date.parse(month + "-01T00:00:00Z"));

const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const DONE = ["Resolved", "Closed", "Canceled"];

/** The name of a rule, as said about the provider or, in a letter, to it. */
export const ruleName = (rule: RuleId, toProvider = false) =>
  toProvider ? RULES[rule].name.replace(/\btheir\b/g, "your").replace(/\bTheir\b/g, "Your").replace("by the provider", "by you") : RULES[rule].name;

/** The facts in the history that carry each rule, in plain sentences with times. */
export function evidence(t: TicketReview, r: ProviderReview, contract: Contract, toProvider = false): { rule: RuleId; text: string }[] {
  const tz = contract.timezone;
  const at = (x: number) => when(x, tz);
  const { groups } = r.terms;
  const name = toProvider ? "You" : r.terms.name;
  const their = toProvider ? "your" : "their";
  const Their = toProvider ? "Your" : "Their";
  const events = t.ticket.events;
  const end = t.contract.resolvedAt ?? Infinity;
  const { lenient } = explainClock(t.ticket, r.terms, contract);
  const out: { rule: RuleId; text: string }[] = [];
  for (const rule of t.rules) {
    const say = (text: string) => out.push({ rule, text });
    if (rule === "missing") {
      const clock = `${duration(t.contract.minutes)} against ${duration(t.contract.target)}`;
      say(`${name} resolved it on ${at(end)}, ${clock}. It is not in the report.`);
    } else if (rule === "not-countable") {
      say(
        t.contract.reason === "resolved-by-other"
          ? "The report counts it, but the history shows another team resolving it."
          : t.contract.reason === "no-terms"
            ? "The report counts it, but the contract has no target for its priority."
            : "The report counts it, but the history shows no resolution that stands in this month.",
      );
    } else if (rule === "arithmetic") {
      const elsewhere = t.contract.segments.filter((s) => s.kind === "elsewhere" && s.group !== "Unassigned" && s.from > t.contract.openedAt);
      const with_ = [...new Set(elsewhere.map((s) => s.group))];
      const reported = `The report says ${t.reported!.level}, ${duration(t.reported!.minutes)}.`;
      if (t.favour === "provider" && t.contract.counted) {
        const away = with_.reduce((s, g) => s + (t.waits[g] ?? 0), 0);
        const explains = away > 0 && Math.abs(t.reported!.minutes - t.contract.minutes - away) <= 5;
        say(
          `${reported} By the contract the history gives ${t.contract.level}, ${duration(t.contract.minutes)}.` +
            (explains ? ` The difference is the time the ticket spent with ${with_.join(" and ")}: ${duration(away)}.` : ""),
        );
      } else say(`${reported} By ${their} own way of counting the history gives ${lenient.level}, ${duration(lenient.minutes)}.`);
    } else if (rule === "handoff") {
      let left: number | null = null;
      let group = "";
      for (const e of events) {
        if (e.field !== "assignment_group" || e.at > end) continue;
        const was = groups.includes(group);
        const is = groups.includes(e.value);
        if (was && !is) left = e.at;
        if (!was && is && left !== null) say(`Passed to ${group} on ${at(left)} and back on ${at(e.at)}. ${Their} earlier time counts too.`);
        group = e.value;
      }
    } else if (rule === "reopen") {
      let done: number | null = null;
      for (const e of events) {
        if (e.field !== "state") continue;
        if (DONE.includes(e.value)) done ??= e.at;
        else if (done !== null) {
          say(`Resolved on ${at(done)}, reopened on ${at(e.at)}, inside the ${plural(r.terms.reopenDays, "business day")} of the contract.`);
          done = null;
        }
      }
    } else if (rule === "downgrade") {
      let level = "";
      for (const e of events) {
        if (e.field !== "priority") continue;
        if (level && e.value > level && e.side === "provider") {
          const breached = t.contract.breachedAt;
          const after = breached && breached <= e.at ? `, ${duration((e.at - breached) / 60_000)} after the ${level} target had passed` : "";
          say(`Opened as ${level}. ${name} lowered it to ${e.value} on ${at(e.at)}${after}.`);
        }
        level ||= e.value;
      }
    } else {
      for (const s of t.contract.segments) {
        if (s.rule !== rule) continue;
        if (rule === "hold-reason") say(`On hold as "${s.hold}" from ${at(s.from)} to ${at(s.to)}. The contract does not list that reason.`);
        if (rule === "hold-not-asked") say(`On hold as "${s.hold}" from ${at(s.from)} to ${at(s.to)}. The history shows no question to the caller by then.`);
        if (rule === "hold-after-reply") say(`The caller answered on ${at(s.from)}. The ticket stayed on hold until ${at(s.to)}.`);
      }
    }
  }
  return out;
}

/** How many tickets the provider can win back before the claim is worth no more than it offered. */
export function survives(r: ProviderReview): { lost: number; open: boolean } {
  const lost = r.ladder.findIndex((c) => c <= r.offered);
  return lost < 0 ? { lost: r.ladder.length, open: true } : { lost, open: false };
}

export interface Advice {
  title: string;
  why: string;
  label: string;
}

export function advise(r: ProviderReview, contract: Contract): Advice {
  const { name } = r.terms;
  const cash = (n: number) => money(n, contract.currency);
  const month = monthName(contract.month).split(" ")[0];
  const moved = r.levels
    .filter((l) => l.contract.tier !== l.reported.tier || l.contract.failed !== l.reported.failed)
    .map((l) => `They report ${l.level} at ${percent(l.reported.percent)}. Your ticket history says ${percent(l.contract.percent)}, and the contract asks for ${l.required} %.`)
    .join(" ");
  const plan = r.plan.length
    ? ` ${r.plan.join(" and ")} has now failed in ${r.plan.map((l) => (r.terms.failedMonthsBefore[l] ?? 0) + 1).join(" and ")} of the last six months, which lets you require an improvement plan.`
    : "";
  if (r.decision === "dispute") {
    const left = r.daysLeft === 0 ? "Today is the last day." : `${plural(r.daysLeft, "business day")} left.`;
    const worth = r.gain > 0 ? (r.offered > 0 ? ` That is a credit of ${cash(r.due)}, not the ${cash(r.offered)} their own figures give.` : ` That is a credit of ${cash(r.due)}. Their own figures give none.`) : "";
    return { label: "Dispute", title: `Dispute the ${month} report of ${name} by ${dayName(r.deadline)}`, why: `${moved}${worth}${plan} ${left}`.trim() };
  }
  if (r.decision === "too-late") {
    return {
      label: "Too late to claim",
      title: `Too late to dispute ${name}: the window closed on ${dayName(r.deadline)}`,
      why: `${moved}${r.gain > 0 ? ` The ${cash(r.gain)} cannot be claimed any more.` : ""} Raise the tickets in the service review instead.${plan}`,
    };
  }
  if (r.decision === "correct") {
    return {
      label: "Correct in their favour",
      title: `Do not bank the ${cash(r.offered)} credit from ${name}`,
      why: `${moved} By the contract ${r.due > 0 ? `only ${cash(r.due)} is due` : "nothing is due"}. Tell them before they find it.${plan}`,
    };
  }
  const n = r.tickets.filter((t) => t.standing).length;
  return {
    label: "Accept",
    title: `Accept the ${month} report of ${name}`,
    why: `${n ? `${plural(n, "ticket")} should be corrected, but the credit stays at ${cash(r.due)}.` : r.tickets.length ? `With what you have given up, the credit stays at ${cash(r.due)}.` : `The ticket history agrees with it. The credit is ${cash(r.due)}.`}${plan}`,
  };
}

export function reviewDateIssue(today: string, r: ProviderReview): string | null {
  return today < r.terms.reportReceived ? `The review date is before the report arrived on ${dayName(r.terms.reportReceived)}.` : null;
}

