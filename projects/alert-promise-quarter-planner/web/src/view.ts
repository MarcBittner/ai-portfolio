import type { Effect, Step } from "./delivery";
import { type Judged, type Option, type Quarter, SKILLS, capacity, kept, used } from "./plan";
import { DRAFT, SETTINGS, TEAM, WORK } from "./sample";
import { readQuarter } from "./tables";

export interface State { tables: [string, string, string]; own: boolean; chosen: string[]; minutes: number; support: number; bigger: number | null; gone: string[]; day: string }
export const FRESH: State = { tables: [SETTINGS, WORK, TEAM], own: false, chosen: DRAFT, minutes: 5, support: 25, bigger: null, gone: [], day: "noon" };

/** The tables, plus what the page changes on top of them. */
export function quarter(s: State): Quarter {
  const q = readQuarter(...s.tables);
  const now = q.days[0].people, people = s.bigger ?? now;
  return {
    ...q, minutes: s.minutes, support: s.support, team: q.team.filter((_, i) => !s.gone.includes(String(i))),
    // a larger customer makes the shared storm larger by the same number of people
    days: q.days.map((d) => ({ ...d, people: d.id === "storm" ? d.people + people - now : people })),
  };
}

export const whole = (n: number) => n.toLocaleString("en-US");
export const money = (thousands: number) => `$${whole(Math.round(thousands))}k`;

export function clock(seconds: number | null): string {
  if (seconds === null) return "not within an hour";
  const m = Math.floor(seconds / 60), s = seconds % 60;
  return m ? `${m} min ${s} s` : `${s} s`;
}

const CAUSE: Record<Step, string> = {
  routine: "It waits behind the routine messages", lookup: "Finding the recipients holds it back most", sms: "Sending the texts holds it back most",
  voice: "The phone calls hold it back most", outage: "No texts leave while the provider is down", zone: "The lost zone takes capacity with it",
};

export function sayCause(c: { step: Step; after: number | null } | null, within: number): string {
  if (!c) return "No single step explains it: several are too slow.";
  const without = c.step === "routine" || c.step === "outage" || c.step === "zone" ? "Without that" : "With that step out of the way";
  return `${CAUSE[c.step]}. ${without}: ${clock(c.after)}${c.after === null || c.after > within ? ", still too slow" : ""}.`;
}

const EFFECT: Record<keyof Effect, (n: number) => string> = {
  lookup: (n) => `looks up ${whole(n)} recipients a second`, sms: (n) => `${whole(n)} texts a second`, push: (n) => `${whole(n)} pushes a second`,
  voice: (n) => `${whole(n)} calls a second`, secondRate: (n) => `second provider sends ${whole(n)} texts a second`, lane: () => "alerts skip the routine queue",
  second: () => "a second provider to switch to", watch: () => "a failure is noticed and switched by the system", spare: () => "a lost zone costs no capacity",
};
export const sayEffect = (e: Effect) => (Object.entries(e) as [keyof Effect, number][]).map(([k, n]) => EFFECT[k](n)).join(", ");

export function headline(q: Quarter, j: Judged, tooMuch: string[] = []): string {
  if (j.broken === 0 && tooMuch.length) return "The alert promise would hold, but this is too much work";
  if (j.broken === 0) return `The alert promise holds on all ${q.days.length} modeled days`;
  return `The alert promise breaks on ${j.broken} of ${q.days.length} modeled days`;
}

/** Skills that are asked for more weeks than there are. */
export function over(q: Quarter, ids: string[]): string[] {
  const have = capacity(q), need = used(q, ids);
  return SKILLS.filter((s) => need[s] > have[s] + 1e-9).map((s) => `${s} is ${Math.round((need[s] - have[s]) * 10) / 10} weeks over`);
}

/** Signed contracts a plan leaves out, as part of a sentence. */
export function leftOut(q: Quarter, ids: string[]): string {
  const out = q.items.filter((i) => i.signed && !ids.includes(i.id)).map((i) => i.name);
  return out.length ? `, but leaves out signed work: ${out.join(", ")}` : "";
}

const list = (a: string[]) => (a.length ? a.join(", ") : "nothing");

export function boardNote(q: Quarter, ids: string[], j: Judged, plan: string[], bestJudged: Judged, help: Option | undefined): string {
  const name = (id: string) => q.items.find((i) => i.id === id)!.name;
  const yes = q.items.filter((i) => ids.includes(i.id)), no = q.items.filter((i) => !ids.includes(i.id) && i.value > 0);
  const same = ids.length === plan.length && ids.every((i) => plan.includes(i));
  const tooMuch = over(q, ids);
  const lines = [
    "This quarter in engineering", "",
    `Our promise: ${q.share}% of the people in an alert are reached within ${q.minutes} minutes.`,
    j.broken === 0 ? `With this plan it holds on all ${q.days.length} modeled days, for up to ${whole(Math.max(...q.days.map((d) => d.people)))} people.`
      : `With this plan it breaks on ${j.broken} of ${q.days.length} modeled days:`,
    ...q.days.flatMap((d, i) => (kept(q, j.times[i]) ? [] : [`- ${d.name}: ${clock(j.times[i])}`])),
    "These times are calculated from the speed of each step. They are not measured in a live alert.", "",
    `We do: ${list(yes.map((i) => i.name))}.`,
    `We do not do this quarter: ${list(no.map((i) => `${i.name} (${money(i.value)}${i.signed ? ", signed" : ""})`))}.`,
    `Revenue in the plan: ${money(j.value)}. Bought services: ${money(j.cost)}.`,
  ];
  if (tooMuch.length) lines.push(`This plan does not fit the team: ${tooMuch.join(", ")}.`);
  if (!same) lines.push("", `The best plan we found ${bestJudged.broken ? `breaks the promise on ${bestJudged.broken} of ${q.days.length} modeled days` : "keeps the promise on all modeled days"} and brings ${money(bestJudged.value)}${leftOut(q, plan)}.`);
  if (same && help && (help.net > 0 || help.fixes > 0 || help.signed > 0))
    lines.push("", [
      `To decide: a ${help.skill === "qa" ? "QA" : help.skill} ${help.kind} for ${money(help.cost)}.`,
      help.fixes > 0 && `That saves ${help.fixes} more ${help.fixes === 1 ? "day" : "days"}.`,
      help.signed > 0 && "That keeps a signed contract.",
      `${help.signed > 0 || help.fixes > 0 ? "It" : "That"} adds ${list(help.brings.map(name))}${help.drops.length ? ` and drops ${list(help.drops.map(name))}` : ""}.`,
      `After bought services it brings ${money(Math.abs(help.gain))} ${help.gain < 0 ? "less" : "more"}, before the ${help.kind} is paid.`,
    ].filter(Boolean).join(" "));
  return lines.join("\n");
}
