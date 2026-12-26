import { daysBetween, say } from "./dates.ts";
import { FAR } from "./forecast.ts";
import type { Forecast } from "./forecast.ts";
import { asFiled, checkDays, look, signed } from "./plan.ts";
import type { Outcome, Slip, Step, Verdict } from "./plan.ts";
import { CRAFTS } from "./types.ts";
import type { Expected, Job, Part, Plan, Studio } from "./types.ts";

export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const craftWord = (c: number) => CRAFTS[c].toLowerCase();
export const one = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 1 });
/** Rounded down, so that 89.6% is not shown as the 90% it missed. */
export const rate = (passed: number, cases: number) => Math.floor((100 * passed) / cases + 1e-9);

export function listed(names: string[]): string {
  return names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
}

/** The part furthest from its bar, or null when every open part is there. */
export function weakest(j: Job, plan: Plan, expected: Expected): Part | null {
  const far = (p: Part) => look(j, p, expected).rounds ?? Infinity;
  const open = j.parts.filter((p) => !plan.ways[p.key] && far(p) > 0);
  return open.sort((a, b) => (far(a) === far(b) ? 0 : far(b) > far(a) ? 1 : -1))[0] ?? null;
}

export function overall(j: Job): number | null {
  const last = j.parts.map((p) => p.rounds.at(-1)).filter((r) => !!r);
  const cases = last.reduce((n, r) => n + r.cases, 0);
  return cases ? rate(last.reduce((n, r) => n + r.passed, 0), cases) : null;
}

export function verdictText(j: Job, v: Verdict, o: Outcome): string {
  const run = o.runs[j.name];
  if (v.kind === "holds") {
    const spare = daysBetween(run.launch!, j.promised);
    return spare ? `Holds, with ${count(spare, "day")} to spare.` : "Holds, with no day to spare.";
  }
  if (v.kind === "empty") return "Every part is held, so nothing is left to launch.";
  if (v.kind === "stuck") {
    const names = v.parts.map((k) => j.parts.find((p) => p.key === k)!.name);
    return `No date. Tests of ${listed(names)} have stopped improving fast enough. More people will not fix that.`;
  }
  if (!run.launch) return `No date within a year: there are not enough ${craftWord(v.kind === "people" ? v.craft : 0)}.`;
  const late = lateBy(j, run.launch);
  if (v.kind === "time") return `${late} late, even with the whole studio on it. It needs less scope or a new date.`;
  return `${late} late. It loses ${one(v.weeks)} weeks waiting for ${craftWord(v.craft)}.`;
}

export function lateBy(j: Job, launch: string): string {
  const days = daysBetween(j.promised, launch);
  return days < 14 ? count(days, "day") : `${one(days / 7)} weeks`;
}

export function forecastText(f: Forecast): string {
  if (f.why === "met") return "At its bar";
  if (f.why === "yours") return `${count(f.rounds!, "round")}, your number`;
  if (f.why === "estimate") return `${count(f.rounds!, "round")}, the team's estimate`;
  if (f.why === "worse") return "Stuck: getting worse";
  if (f.why === "flat" && f.distance === null) return "Stuck: no gain in the last tests";
  if (f.stuck) return `Stuck: ${f.distance} rounds away at this pace, more than ${FAR}`;
  return `${count(f.rounds!, "more round")}`;
}

const short = (key: string) => key.split(" / ").slice(1).join(" / ");

export function stepText(s: Studio, plan: Plan, o: Outcome, step: Step): { what: string; how: string } {
  const job = step.job ? s.jobs.find((j) => j.name === step.job)! : null;
  if (step.kind === "order") return { what: "Change who gets people first", how: `New order: ${plan.order.map((n, i) => `${i + 1} ${n}`).join(", ")}.` };
  if (step.kind === "hold") {
    return { what: `${job!.name}: launch without ${short(step.part!)}`, how: "It comes back once it passes. Its share of the fee waits until then." };
  }
  if (step.kind === "check") {
    const p = job!.parts.find((x) => x.key === step.part)!;
    return {
      what: `${job!.name}: a person approves each ${short(step.part!)} output`,
      how: `${p.outputs.toLocaleString("en-US")} outputs a week at ${one(p.minutes)} min is ${one(checkDays(p))} reviewer days a week, counted for 8 weeks.`,
    };
  }
  if (step.kind === "free") {
    const c = step.craft!;
    return {
      what: `Book ${step.count === 1 ? "one freelancer" : `${step.count} freelancers`} for 4 weeks: ${craftWord(c)}`,
      how: s.crew.lead[c] ? `Starts in ${count(s.crew.lead[c], "week")}, five days a week.` : "Starts this week, five days a week.",
    };
  }
  const run = o.runs[job!.name];
  return { what: `${job!.name}: move the date from ${say(job!.promised)} to ${say(run.launch!)}`, how: "The client has to agree." };
}

export function withoutText(step: Step): string {
  if (step.kind === "late") return "";
  if (!step.without.length) return "Without it, no date changes.";
  const slip = step.without.filter((n) => !step.noDate.includes(n));
  const says = [
    ...(step.noDate.length ? [`${listed(step.noDate)} ${step.noDate.length === 1 ? "has" : "have"} no date`] : []),
    ...(slip.length ? [`${listed(slip)} ${slip.length === 1 ? "slips" : "slip"}`] : []),
  ];
  return `Without it, ${says.join(" and ")}.`;
}

/** What was searched. Says "every" only when the search was complete. */
export function weighedText(launches: number, complete: boolean): string {
  if (complete) return "Weighed: every order of the launches, each hold and hand check your data allows, and up to two freelancers. Fewest lost launches first, then lowest cost.";
  return launches > 6
    ? "With more than six launches not every order is tried, only those with one launch moved. A cheaper plan may exist."
    : "There are too many combinations to try them all, so the search was cut short. A cheaper plan may exist.";
}

/** Clients who keep their date only if they accept a launch without a part, or with a person checking it. */
export function agreeText(s: Studio, plan: Plan): string[] {
  return signed(s).flatMap((j) => {
    const of = (way: string) => j.parts.filter((p) => plan.ways[p.key] === way).map((p) => p.name);
    const [held, checked] = [of("hold"), of("check")];
    const asks = [...(held.length ? [`launch without ${listed(held)}`] : []), ...(checked.length ? [`have ${listed(checked)} approved by a person`] : [])];
    return asks.length ? [`${j.name} to ${asks.join(" and ")}`] : [];
  });
}

export function moreText({ name, hit, fixedMissed, extra }: Slip): string {
  if (!hit.length) return "no date is lost.";
  const own = (names: string[]) => listed(names.map((n) => (n === name ? "it" : n)));
  const slip = hit.filter((n) => !fixedMissed.includes(n));
  return [
    ...(fixedMissed.length ? [`${own(fixedMissed)} ${fixedMissed.length === 1 ? "misses its fixed date" : "miss their fixed dates"}`] : []),
    ...(slip.length ? [`${own(slip)} ${slip.length === 1 ? "slips" : "slip"}`] : []),
    `${money(extra)} more.`,
  ].join(", ");
}

export function refusedText(key: string): string {
  const at = key.indexOf(":");
  const [kind, name] = [key.slice(0, at), key.slice(at + 1)];
  if (kind === "late") return `${name} will not move its date`;
  if (kind === "free") return `no freelance ${craftWord(Number(name))}`;
  const [job] = name.split(" / ");
  return kind === "hold" ? `${job} will not launch without ${short(name)}` : `${job} will not have ${short(name)} checked by a person`;
}

/** The plan as plain text, to paste into a message. */
export function callList(s: Studio, plan: Plan, o: Outcome, list: Step[]): string {
  const lines = [`Launch call, Monday ${say(s.monday)}`, ""];
  list.forEach((step, i) => {
    const t = stepText(s, plan, o, step);
    lines.push(`${i + 1}. ${t.what}${step.cost ? ` (${money(step.cost)})` : ""}. ${t.how}`);
  });
  if (!list.length) lines.push("No change this week.");
  lines.push("", `Cost of the plan: ${money(o.cost.total)}`, "", "Dates");
  for (const n of plan.order) {
    const j = s.jobs.find((x) => x.name === n)!;
    lines.push(`- ${n}: promised ${say(j.promised)}, forecast ${o.runs[n].launch ? say(o.runs[n].launch!) : "none"}`);
  }
  return lines.join("\n");
}

export function samePlan(s: Studio, plan: Plan): boolean {
  const f = asFiled(s);
  return f.order.join("\n") === plan.order.join("\n") && !Object.keys(plan.ways).length && plan.freelance.every((n) => !n);
}
