import { show } from "./calendar";
import { calendarFor, openParts, type Plan, settledRoute } from "./engine";
import { type Call, CALLS, type Day, type Part, type Project } from "./types";

export const CALL_NAME: Record<Call, string> = {
  test: "Test first",
  build: "Build as drawn",
  both: "Carry both",
  fallback: "Take the fallback",
};

export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const percent = (x: number) => (x > 0.995 && x < 0.9999999 ? "over 99%" : x > 0 && x < 0.005 ? "under 1%" : `${Math.round(x * 100)}%`);
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
const partOf = (p: Project, name: string) => p.parts.find((x) => x.name === name)!;

/** Why a test cannot be done at all, or null. */
export function blockedReason(p: Project, plan: Plan, name: string): string | null {
  const { test } = plan.options.get(name)!;
  const u = partOf(p, name).unknown!;
  const closes = plan.last.get(name)!.bothOpen;
  if (!test.blocked) return null;
  if (closes < p.today) return `A route closed on ${show(closes)}, before the planning day, so an answer comes too late.`;
  if (test.blocked === "skill") return `Nobody on the project can test ${u.skill}.`;
  return test.earliest! > closes
    ? `A test would run until ${show(test.earliest! - 1)} at best, and a route closes on the morning of ${show(closes)}.`
    : `The person who can test ${u.skill} leaves before the test would end.`;
}

function sideEffects(plan: Plan, name: string, call: Call): string {
  const other = plan.options.get(name)![call].calls;
  const moved = [...other].filter(([n, c]) => n !== name && plan.calls.get(n) !== c);
  return moved.length ? ` It moves ${moved.map(([n, c]) => `${n} to “${CALL_NAME[c]}”`).join(" and ")}.` : "";
}

export function optionNote(p: Project, plan: Plan, name: string, call: Call): string {
  const part = partOf(p, name);
  const u = part.unknown!;
  const option = plan.options.get(name)![call];
  if (call === "test") {
    const blocked = blockedReason(p, plan, name);
    if (blocked) return blocked;
    if (option.total === Infinity) return "The tests you fixed leave no days for this one.";
    return `${plural(u.testDays, "day")} on the bench and ${money(u.testCost)} of parts. Only the route that works gets built.${sideEffects(plan, name, call)}`;
  }
  const late = option.worstSlip ? ` With this call the project opens on time in ${percent(option.onTime)} of cases, and up to ${plural(option.worstSlip, "day")} late.` : "";
  const fails = percent(1 - u.odds / 100);
  const what = {
    build: `In ${fails} of cases it fails on the finished part, and the fallback is ordered only then.`,
    both: `Pays ${money(u.fallback.cost)} for a fallback that is thrown away if the idea works.`,
    fallback: `Gives up an idea worth ${money(u.ideaValue)} without trying it.`,
  }[call];
  return what + late + sideEffects(plan, name, call);
}

/** The next cheapest thing to do, for the sentence that defends a call. */
export function runnerUp(plan: Plan, name: string): { call: Call; extra: number } {
  const options = plan.options.get(name)!;
  const mine = plan.calls.get(name)!;
  const call = CALLS.filter((c) => c !== mine).sort((a, b) => options[a].total - options[b].total)[0];
  return { call, extra: options[call].total - options[mine].total };
}

export function reason(p: Project, plan: Plan, name: string): string {
  const call = plan.calls.get(name)!;
  const part = partOf(p, name);
  if (call === "test") {
    const slot = plan.tests.find((t) => t.part === name)!;
    const spare = calendarFor(p).between(slot.end, plan.last.get(name)!.bothOpen);
    return `${slot.person} can start ${show(slot.start)} and has the answer on ${show(slot.end - 1)}, with ${plural(spare, "working day")} to spare before a route closes.`;
  }
  const blocked = blockedReason(p, plan, name);
  if (blocked) return blocked;
  const { test, [call]: mine } = plan.options.get(name)!;
  if (part.lock) return "This is your own call.";
  if (test.total === Infinity) return "The tests you fixed leave no days for this one.";
  return `Testing it would cost ${money(test.total - mine.total)} more over the whole project.${sideEffects(plan, name, "test")}`;
}

/** What an edit did to the plan, the edited part first. */
export function changes(before: Project, was: Plan, after: Project, now: Plan): string[] {
  const out: string[] = [];
  const edited = (x: Part) => (before.parts.includes(x) ? 1 : 0);
  for (const part of [...after.parts].sort((a, b) => edited(a) - edited(b))) {
    const old = before.parts.find((x) => x.name === part.name);
    if (part.settled && !old?.settled) {
      const route = settledRoute(part);
      out.push(
        `${part.name}: the test ${part.settled === "works" ? "passed" : "failed"} (${part.lastResult}). “${route.label}” can start ${show(calendarFor(after).next(Math.max(after.today, part.notBefore ?? after.today)))} and has to start by ${show(now.last.get(part.name)!.drawn)}.`,
      );
      if (Math.abs(was.onTime - now.onTime) <= 0.001) out.push(`The project still opens on time in ${percent(now.onTime)} of cases.`);
      continue;
    }
    if (part.tally && part.tally.total !== old?.tally?.total && !part.settled) {
      out.push(`${part.name}: not settled (${part.lastResult}). It needs ${plural(part.unknown!.testDays, "more day")} on the bench.`);
    }
    const [a, b] = [was.calls.get(part.name), now.calls.get(part.name)];
    if (a && b && a !== b) out.push(`${part.name}: ${CALL_NAME[a]} → ${CALL_NAME[b]}. ${reason(after, now, part.name)}`);
  }
  for (const name of now.brokenLocks) out.push(`${name}: your call to test it can no longer be done, so the plan chose again.`);
  if (Math.abs(was.onTime - now.onTime) > 0.001) out.push(`Chance of opening on time: ${percent(was.onTime)} → ${percent(now.onTime)}.`);
  if (Math.round(was.cash) !== Math.round(now.cash)) out.push(`Expected spend: ${money(was.cash)} → ${money(now.cash)}.`);
  return out;
}

export interface Todo {
  day: Day;
  text: string;
}

/** Everything that starts, or has to start, in the next ten working days. */
export function mondayList(p: Project, plan: Plan): Todo[] {
  const cal = calendarFor(p);
  const horizon = cal.finish(cal.next(p.today), 10);
  const out: Todo[] = [];
  for (const t of plan.tests) {
    const u = partOf(p, t.part).unknown!;
    if (u.testLead) out.push({ day: p.today, text: `Order the test parts for ${t.part} (${money(u.testCost)}).` });
    out.push({ day: t.start, text: `${t.person} starts testing ${t.part}: ${plural(u.testDays, "day")}.` });
  }
  const start = (part: Part, label: string, by: Day) => {
    if (by < p.today) out.push({ day: p.today, text: `Start ${part.name}, “${label}”. It should have started by ${show(by)}.` });
    else out.push({ day: by, text: `Last day to start ${part.name}, “${label}”.` });
  };
  const waiting = new Set(openParts(p).map((x) => x.name));
  for (const part of p.parts) {
    const last = plan.last.get(part.name)!;
    const call = plan.calls.get(part.name);
    if (!call && !part.needs.some((n) => waiting.has(n))) start(part, settledRoute(part).label, last.drawn);
    if (call === "build" || call === "both") start(part, part.drawn.label, last.drawn);
    if (call === "fallback" || call === "both") start(part, part.unknown!.fallback.label, last.fallback!);
  }
  return out.filter((x) => x.day < horizon).sort((a, b) => a.day - b.day);
}

export function brief(p: Project, plan: Plan): string {
  const lines = [
    `${p.name}`,
    `Planned from ${show(p.today)}. Opens ${show(p.opening)}.`,
    "",
    `Chance of opening on time: ${percent(plan.onTime)} with this plan, ${percent(plan.untested.onTime)} if every open idea is built as drawn.`,
    `Expected spend ${money(plan.cash)}, at most ${money(plan.worstCash)}. Budget ${money(p.budget)}.`,
    "",
    "Next ten working days",
    ...mondayList(p, plan).map((x) => `- ${show(x.day)}: ${x.text}`),
    "",
    "Open questions",
    ...openParts(p).map((x) => `- ${x.name}: ${CALL_NAME[plan.calls.get(x.name)!]}. ${reason(p, plan, x.name)}`),
  ];
  const done = p.parts.filter((x) => x.settled);
  if (done.length) {
    lines.push("", "Settled", ...done.map((x) => `- ${x.name}: ${settledRoute(x).label}. ${x.lastResult}.`));
  }
  return lines.join("\n");
}
