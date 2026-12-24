/** What the learner earned, what happens to each open item, and who covers a gap. Pure: no clock, no database. */

export type Rule = "by_day" | "count_day" | "by_month";
export type Kind = "order" | "claim" | "renewal";
export type State = "paid" | "sent" | "review" | "approved" | "ordered" | "shipped" | "active" | "cancelled" | "declined" | "stopped";
export type Cover = "program" | "after_notice" | "after_leaving";

export interface Term { rule: Rule; term_start: string; term_end: string; count_day: string | null; released: number; left_on: string; notice_on: string }
export interface Item { id: number; kind: Kind; what: string; amount: number; bought_on: string; state: State }
export interface Line { id: number; what: string; kind: Kind; amount: number; bought_on: string; state: State; action: Action; counts: boolean; why: string }
export type Action = "keep" | "wait" | "pay" | "decline" | "cancel" | "stop" | "closed";
export interface Choice { id: Cover; label: string; family: number; program: number; why: string; advised: boolean }
export interface Plan {
  earned: number; earnedWhy: string; spent: number; shortfall: number; back: number; lines: Line[]; choices: Choice[];
}

const DAY = 86_400_000;
const utc = (d: string) => Date.parse(`${d}T00:00:00Z`);
export const daysBetween = (a: string, b: string) => Math.round((utc(b) - utc(a)) / DAY);
export const usd = (cents: number) =>
  `${cents < 0 ? "-" : ""}$${Math.floor(Math.abs(cents) / 100).toLocaleString("en-US")}.${String(Math.abs(cents) % 100).padStart(2, "0")}`;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const date = (d: string) => `${Number(d.slice(8))} ${MONTHS[Number(d.slice(5, 7)) - 1]}`;

/** `left_on` is the first day the learner is no longer enrolled. */
export function earned(t: Term): { cents: number; why: string } {
  if (t.left_on <= t.term_start) return { cents: 0, why: "The learner left before the term began." };
  if (t.left_on > t.term_end) return { cents: t.released, why: "The learner stayed for the whole term." };
  if (t.rule === "count_day") {
    const there = t.left_on > t.count_day!;
    return there
      ? { cents: t.released, why: `Enrolled on the count day, ${date(t.count_day!)}: the whole amount is earned.` }
      : { cents: 0, why: `Not enrolled on the count day, ${date(t.count_day!)}: nothing is earned.` };
  }
  if (t.rule === "by_month") {
    const index = (d: string) => Number(d.slice(0, 4)) * 12 + Number(d.slice(5, 7));
    const last = new Date(utc(t.left_on) - DAY).toISOString().slice(0, 10);
    const all = index(t.term_end) - index(t.term_start) + 1;
    const started = index(last) - index(t.term_start) + 1;
    return { cents: Math.floor((t.released * started) / all), why: `${started} of ${all} months started.` };
  }
  const all = daysBetween(t.term_start, t.term_end) + 1;
  const there = daysBetween(t.term_start, t.left_on);
  return { cents: Math.floor((t.released * there) / all), why: `${there} of ${all} days enrolled.` };
}

function decide(i: Item, t: Term): [Action, boolean, string] {
  const enrolled = i.bought_on < t.left_on;
  switch (i.state) {
    case "paid": return ["keep", true, "Already paid."];
    case "sent": return ["wait", true, "The bank has it. It cannot be called back."];
    case "approved": return ["pay", true, enrolled ? "Bought before leaving and approved." : "Already approved. The family was told yes."];
    case "review": return enrolled ? ["pay", true, "Bought before leaving, still in review. Your approval of the case approves this claim too."] : ["decline", false, `Bought on or after ${date(t.left_on)}, and nobody approved it yet.`];
    case "ordered": return enrolled ? ["pay", true, "Ordered before leaving."] : ["cancel", false, "Ordered after leaving and not shipped yet."];
    case "shipped": return ["pay", true, "Shipped. The vendor will bill it."];
    case "active": return ["stop", false, "No more renewals."];
    default: return ["closed", false, "Closed."];
  }
}

export function makePlan(t: Term, items: Item[]): Plan {
  const { cents, why } = earned(t);
  const lines = items.map((i): Line => {
    const [action, counts, because] = decide(i, t);
    return { ...i, action, counts, why: because };
  });
  const sum = (f: (l: Line) => boolean) => lines.filter((l) => l.counts && f(l)).reduce((a, l) => a + l.amount, 0);
  const spent = sum(() => true);
  const shortfall = Math.max(0, spent - cents);
  const afterNotice = Math.min(shortfall, sum((l) => l.bought_on >= t.notice_on));
  const afterLeaving = Math.min(shortfall, sum((l) => l.bought_on >= t.left_on));
  const choices: Choice[] = [];
  if (shortfall > 0) {
    const add = (id: Cover, label: string, family: number, because: string) =>
      choices.push({ id, label, family, program: shortfall - family, why: because, advised: false });
    add("program", "The program covers it", 0, "The family is asked for nothing.");
    if (afterNotice > 0) add("after_notice", "Bill what was bought after the notice", afterNotice, "The notice had come by then. Check first that the family knew.");
    if (afterLeaving > afterNotice) add("after_leaving", "Bill what was bought after leaving", afterLeaving,
      `${usd(afterLeaving - afterNotice)} of it was bought before the notice, while the wallet still said yes.`);
    (choices.find((c) => c.id === "after_notice") ?? choices[0]).advised = true;
  }
  return { earned: cents, earnedWhy: why, spent, shortfall, back: t.released - Math.min(spent, cents), lines, choices };
}

/** A settlement may run without a person only if nothing is left to judge. */
export function whyPerson(p: Plan, limit: number): string | null {
  if (p.choices.some((c) => c.id === "after_notice")) return "Something was bought after the notice. Someone must decide whether to bill the family.";
  if (p.lines.some((l) => l.state === "review")) return "A claim is still in review. Someone must read it before it is paid or declined.";
  if (p.shortfall > limit) return `${usd(p.shortfall)} more was spent than earned. The limit for settling without a person is ${usd(limit)}.`;
  return null;
}
