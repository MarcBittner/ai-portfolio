import { KIND_NAME } from "./types";
import type { Action, Plan, Program } from "./types";
import { days, long, short } from "./dates";
import { arrival, approve, cause, current, name, search, solve } from "./engine";

export interface Advice {
  now: Plan;
  /** the usual answer: fly the late kit, change nothing else */
  airOnly: Plan;
  plan: Plan | null;
  /** false when the search ran out of steps, so a missing plan does not mean there is none */
  complete: boolean;
  /** cheapest plan when the spending limit is lifted, only if the limit changes the answer */
  noLimit: Plan | null;
  /** action id -> how much more the best plan costs when that action is not allowed; null = no plan at all; absent = not known */
  worth: Record<string, number | null>;
  /** late room -> extra cost of opening it on time as well; null = cannot be done under these rules; absent = not known */
  holdPrice: Record<string, number | null>;
}

export function advise(p: Program): Advice {
  const free = { ...p, venues: p.venues.map((v) => ({ ...v, hold: false })) };
  const airOnly = solve({ ...free, levers: { move: false, air: true, crews: false, shift: false, hire: false } })!;
  const { plan, complete } = search(p);
  const open = p.limit === null ? plan : solve({ ...p, limit: null });
  const noLimit = open && (!plan || open.total < plan.total) ? open : null;
  const worth: Advice["worth"] = {};
  const holdPrice: Advice["holdPrice"] = {};
  // Differences between two unproven plans would be noise.
  if (plan?.proven) {
    for (const a of plan.actions) {
      const other = search(p, new Set([a.id]));
      if (other.complete) worth[a.id] = other.plan && other.plan.total - plan.total;
    }
    for (const x of plan.visits.filter((o) => o.late > 0)) {
      const other = search({ ...p, venues: p.venues.map((v) => (v.id === x.venue ? { ...v, hold: true } : v)) });
      if (other.complete) holdPrice[x.venue] = other.plan && other.plan.total - plan.total;
    }
  }
  return { now: current(p), airOnly, plan, complete, noLimit, worth, holdPrice };
}

/** True when the plan leaves every crew, order and date as it is. Trading places in a queue is free but is a change. */
export const unchanged = (now: Plan, plan: Plan): boolean => plan.actions.length === 0
  && plan.visits.every((x, i) => x.crew === now.visits[i].crew && x.start === now.visits[i].start);

export function actionText(p: Program, a: Action): string {
  const kitName = (id: string) => `${KIND_NAME[p.kits.find((k) => k.id === id)!.kind].toLowerCase()} ${id}`;
  switch (a.type) {
    case "move": return `Send ${kitName(a.kit)} to ${name(p, a.venue)}${a.from ? ` instead of ${name(p, a.from)}` : ", from spare stock"}`;
    case "air": return `Fly ${kitName(a.kit)} to ${name(p, a.venue)} instead of shipping it by sea`;
    case "crew": return `Give ${name(p, a.venue)} to ${a.crew} instead of ${a.from}`;
    case "shift": return `Commission ${name(p, a.venue)} at night to save ${days(p.rules.shiftSaves)}`;
    case "hire": return `Bring in ${a.crew}`;
  }
}

/** What an approved change makes someone do. Shown beside the action. */
export function actionTask(p: Program, a: Action): string {
  switch (a.type) {
    case "move": return `Reissue its bill of materials and single line: ${days(p.rules.moveDays)}`;
    case "air": return `Lands ${days(p.rules.seaDays - p.rules.airDays)} sooner`;
    case "crew": return "Rebook flights and hotels";
    case "shift": return "Agree night access with the partner";
    case "hire": return "Travel, visas and day rates";
  }
}

/** Rooms that keep their crew but trade places in its queue. Costs nothing, so it is not an action. */
export function reordered(p: Program, plan: Plan): string[] {
  const out: string[] = [];
  const old = (id: string) => p.venues.find((v) => v.id === id)!;
  for (const a of plan.visits) for (const b of plan.visits) {
    if (a.crew === b.crew && old(a.venue).crew === a.crew && old(b.venue).crew === a.crew
      && a.start < b.start && old(a.venue).visit > old(b.venue).visit) {
      out.push(`${a.crew} does ${name(p, a.venue)} before ${name(p, b.venue)}`);
    }
  }
  return out;
}

export function changes(p: Program, before: Plan | null, after: Plan | null): { gone: string[]; fresh: string[] } {
  // A move is the same decision wherever the kit came from, so ids are compared, plus the crew's name.
  const key = (a: Action) => (a.type === "crew" ? `${a.id}=${a.crew}` : a.id);
  const has = (plan: Plan | null, a: Action) => plan?.actions.some((b) => key(b) === key(a)) ?? false;
  return {
    gone: (before?.actions ?? []).filter((a) => !has(after, a)).map((a) => actionText(p, a)),
    fresh: (after?.actions ?? []).filter((a) => !has(before, a)).map((a) => actionText(p, a)),
  };
}

export interface Brief {
  to: string;
  text: string;
}

/** Three messages that say what the plan needs from each reader, with the dates it rests on. */
export function briefs(p: Program, plan: Plan): Brief[] {
  const q = approve(p, plan);
  const of = <T extends Action["type"]>(t: T) => plan.actions.filter((a): a is Extract<Action, { type: T }> => a.type === t);
  const factory = plan.visits.flatMap((x) => Object.values(x.kits).map((id) => ({ x, k: q.kits.find((o) => o.id === id)! })))
    .filter(({ k }) => k.state === "factory");
  const hq = [
    "What we need from headquarters:",
    ...factory.map(({ x, k }) => `- ${k.id} passes its acceptance test by ${short(Math.max(k.date, p.today))} and ships by ${k.air ? "air" : "sea"} to ${name(p, x.venue)}, on site ${short(arrival(k, q, false, false))}.`),
    ...of("hire").map((a) => `- ${a.crew} ready to start on ${short(plan.visits.filter((x) => x.crew === a.crew).sort((m, n) => m.start - n.start)[0].start)}.`),
    ...plan.visits.filter((x) => p.venues.find((v) => v.id === x.venue)!.pilot)
      .map((x) => `- ${name(p, x.venue)} is ready on ${short(x.open)}${x.late ? `, ${days(x.late)} after the funding review. Please move the review.` : ", in time for the funding review."}`),
  ];
  const partners = plan.visits.filter((x) => !p.venues.find((v) => v.id === x.venue)!.pilot).map((x) => {
    const v = p.venues.find((o) => o.id === x.venue)!;
    return x.late
      ? `- ${v.name}: opens ${long(x.open)}, ${days(x.late)} after "${v.film}". The cause: ${cause(p, plan, x.venue)}.`
      : `- ${v.name}: opens ${long(x.open)}, in time for "${v.film}" on ${short(v.target)}. We need the room by ${short(Math.max(v.room, p.today))}.`;
  });
  const team = [
    ...plan.actions.filter((a) => a.type !== "air" && a.type !== "hire").map((a) => `- ${actionText(p, a)}. ${actionTask(p, a)}.`),
    ...reordered(p, plan).map((t) => `- ${t}.`),
    ...p.crews.filter((c) => plan.visits.some((x) => x.crew === c.id)).map((c) =>
      `- ${c.id}: ${plan.visits.filter((x) => x.crew === c.id).sort((a, b) => a.start - b.start).map((x) => `${name(p, x.venue)} from ${short(x.start)}`).join(", ")}.`),
  ];
  return [
    { to: "Headquarters", text: hq.length > 1 ? hq.join("\n") : "Nothing is needed from headquarters for this plan." },
    { to: "Partners, each its own line", text: ["Opening dates to confirm:", ...partners].join("\n") },
    { to: "Project managers", text: ["Changes and crew order:", ...team].join("\n") },
  ];
}

