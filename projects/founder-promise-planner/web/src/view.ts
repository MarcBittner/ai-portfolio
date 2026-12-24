import { show, weekDays, workdays } from "./dates";
import { canWait, isProper, gains, type Answer, type Bar, type Shortage, type Solution } from "./engine";
import type { Plan, Pledge } from "./types";

export const num = (x: number) => (Math.round(x * 10) / 10).toString();
export const money = (x: number) => "$" + Math.round(x).toLocaleString("en-US");
export const plural = (n: number, one: string) => `${num(n)} ${one}${num(n) === "1" ? "" : "s"}`;
const join = (xs: string[]) => xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs.at(-1)}`;

const pieceName = (plan: Plan, id?: string) => plan.pieces.find((p) => p.id === id)?.name ?? "";
const customer = (plan: Plan, id?: string) => plan.promises.find((p) => p.id === id)?.customer ?? "";

export function holdsText(plan: Plan, s: Solution): string {
  if (!plan.promises.length) return "Nothing is promised yet. Read a note or add a promise.";
  const ahead = s.checkpoints.filter((c) => c.available - c.needed >= 0);
  const tight = ahead.reduce((a, b) => (b.available - b.needed < a.available - a.needed ? b : a), ahead[0]);
  const spare = Math.max(0, tight.available - tight.needed);
  return `The tightest date is ${show(tight.date)}: ${num(tight.needed)} build days of work due, ${num(tight.available)} available, ${num(spare)} to spare.`;
}

export function shortageText(plan: Plan, s: Shortage): string {
  const who = join(s.customers.map((id) => customer(plan, id)));
  if (s.kind === "blocked")
    return `${who} accepts only the proper way for "${pieceName(plan, s.piece)}" by ${show(s.date)}, and another way is built or was chosen by you. Under "Ways to build", press "Let the planner choose", or ask them.`;
  if (s.kind === "hands")
    return `From ${show(s.date)}, hand work for live customers would take ${num(s.needed)} days a week. ${num(Math.max(0, s.available))} are left after support.`;
  if (!s.customers.length)
    return `Every customer date can be met, but only with shortcuts and hand work that cannot be repaid by ${show(s.date)}: `
      + `at least ${num(s.needed)} build days are needed, ${num(s.available)} are available.`;
  return `By ${show(s.date)}, for ${who}, at least ${num(s.needed)} build days are needed and ${num(s.available)} are available. That already uses the quickest mix that keeps every earlier date.`;
}

export function answerText(plan: Plan, a: Answer): { title: string; detail: string; button: string } {
  const p = plan.promises.find((x) => x.id === a.promise);
  const late = (from: string, to: string) => plural(workdays(plan.from, to) - workdays(plan.from, from), "working day");
  const button = "Choose this answer";
  if (a.kind === "move" && p)
    return { title: p.signed ? `Ask ${p.customer} to agree to ${show(a.date!)}` : `Tell ${p.customer}: all of it, by ${show(a.date!)}`, button,
      detail: `${p.signed ? "Their date is signed, so they must agree. " : ""}${late(p.date, a.date!)} later than promised. About ${money(a.price)} of their first year arrives later.` };
  if (a.kind === "part" && p)
    return { title: `Tell ${p.customer}: yes to ${show(p.date)}, and "${pieceName(plan, a.piece)}" on ${show(a.date!)}`, button,
      detail: `${p.signed ? "Their date is signed, so they must agree. " : ""}One part comes ${late(p.needs.find((n) => n.piece === a.piece)!.by ?? p.date, a.date!)} later, the rest stays. About ${money(a.price)} of their first year arrives later.` };
  if (a.kind === "several" || a.kind === "all") {
    const changes = plan.promises.flatMap((x) => {
      const y = a.plan.promises.find((z) => z.id === x.id)!;
      return x.date === y.date ? [] : [`${x.customer} to ${show(y.date)}`];
    });
    return { title: `Move ${join(changes)}`, button,
      detail: `${plan.promises.length > 1 ? "No single change is enough. " : ""}${a.kind === "all" ? "Signed dates move too, so those customers must agree. " : ""}About ${money(a.price)} of first-year money arrives later.` };
  }
  if (a.kind === "hands")
    return { title: `Find ${a.buildDays} build days a week instead of ${plan.buildDays}`, button: "Plan with these days",
      detail: `Keeps every date as promised. The extra ${plural((a.buildDays! - plan.buildDays) * 1, "day")} a week must come out of calls and hiring, or from a contractor, every week until ${show(plan.until)}.` };
  return { title: `It would fit with "${a.way!.label}"`, button: "Accept the risk", detail: `${pieceName(plan, a.piece)}: ${a.warning}` };
}

/** Why an answer fits: what is built another way, and what that does to the work. */
export function whyText(plan: Plan, a: Answer): string {
  const g = gains(plan, a.plan);
  if (!g) return "";
  const how = g.swaps.map((s) => `${s.piece.name}: "${s.to.label}" instead of "${s.from.label}".`).join(" ")
    || "The same ways of building fit, with less hand work or more build days.";
  return `Why it fits: ${num(g.after)} build days of work instead of ${num(g.before)}, and ${num(g.available)} are available. ${how}`;
}

export const logLine = (plan: Plan, a: Answer) => answerText(plan, a).title + (a.kind === "door" ? ". Risk accepted." : ".");

export function decisionNote(plan: Plan, s: Solution, bars: Bar[], log: string[]): string {
  const answer = (p: Pledge) => {
    const start = workdays(plan.from, p.date) === 0;
    const now = p.needs.filter((n) => !n.by).map((n) => pieceName(plan, n.piece));
    const later = p.needs.filter((n) => n.by).map((n) => `${pieceName(plan, n.piece)} by ${show(n.by!)}`);
    return `- ${p.customer} (${p.signed ? "signed" : "not signed"}): ${start ? "live since" : "live by"} ${show(p.date)} with ${join(now) || "nothing yet"}.`
      + (later.length ? ` Then ${join(later)}.` : "");
  };
  const days = weekDays(plan.from);
  const week = bars.filter((b) => b.start < days - 1e-6).map((b, i) =>
    `${i + 1}. ${b.piece.name}: ${b.kind === "payback" ? "replace the shortcut with the proper way" : b.way.label} (${plural(b.days, "day")}${b.finish > days + 1e-6 ? ", continues next week" : ""})`);
  const loans = s.picks.filter((x) => !isProper(x.way)).map((x) => {
    const how = x.way.oneWay ? `cannot be undone. ${x.way.oneWay}`
      : x.payback > 0 ? `replaced by ${show(payday(plan, x.paybackDue))}, ${plural(x.payback, "day")}${x.hand > 0 ? `. Hand work until then: ${plural(x.hand, "day")}` : ""}`
        : canWait(x.way) ? "good enough to keep" : "already repaid";
    return `- ${x.piece.name}: ${x.way.label}. ${how[0].toUpperCase()}${how.slice(1)}${how.endsWith(".") ? "" : "."}`;
  });
  const doors = s.picks.filter((x) => isProper(x.way)).flatMap((x) => x.piece.ways.filter((w) => w.oneWay).map((w) => `- Not "${w.label}" for ${x.piece.name}. ${w.oneWay}`));
  const end = s.checkpoints.at(-1)!;
  const part = (title: string, lines: string[]) => (lines.length ? [`${title}\n${lines.join("\n")}`] : []);
  return [
    `Decision note, week of ${show(plan.from, true)}`,
    ...part("What we tell customers", [...plan.promises].sort((a, b) => a.date.localeCompare(b.date)).map(answer)),
    ...part("This week", week),
    ...part("Shortcuts we take", loans),
    ...part("Shortcuts we refuse", doors),
    ...part("Decided", log.map((l) => `- ${l}`)),
    `Until ${show(plan.until)}: ${num(end.needed)} of ${num(end.available)} build days are spoken for, at ${plan.buildDays} a week.`,
  ].join("\n\n");
}

const payday = (plan: Plan, day: number) => {
  const named = [plan.until, ...plan.promises.flatMap((p) => [p.date, ...p.needs.flatMap((n) => (n.by ? [n.by] : []))])];
  return named.find((d) => workdays(plan.from, d) === day) ?? plan.until;
};
