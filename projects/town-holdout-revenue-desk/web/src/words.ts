import type { Analysis } from "./engine";
import { splitMoney } from "./engine";
import { JOB_KEYS, JOBS } from "./jobs";
import type { Change, Job, JobOrUnread, Room, Rules, Scope } from "./types";

export const money = (n: number): string => {
  const a = Math.abs(n), sign = n < 0 && Math.round(a) > 0 ? "−" : "";
  return sign + (a >= 999_500 ? `$${(a / 1e6).toFixed(2)}M` : a >= 1000 ? `$${Math.round(a / 1000)}k` : `$${Math.round(a)}`);
};
export const signed = (n: number) => (Math.round(n) > 0 ? "+" : "") + money(n);
/** Keeps a minus sign on the same line as its amount. */
export const joined = (text: string) => text.replace(/−\$/g, "−\u2060$");
export const whole = (n: number) => Math.round(n).toLocaleString("en-US");
export const percent = (part: number, all: number) => (all ? `${Math.round((part / all) * 100)}%` : "none yet");
export const monthName = (m: string) => new Date(`${m}-01T00:00:00Z`).toLocaleString("en-US", { month: "long", timeZone: "UTC" });
export const range = (e: { lo: number; hi: number }) => `${signed(e.lo)} to ${signed(e.hi)}`;

export const CALLS: Record<Analysis["call"]["kind"], string> = {
  ship: "Ship it everywhere", "ship-part": "Ship part of it", stop: "Stop it", "keep-testing": "Keep testing", "cannot-tell": "No test can settle this", "no-call": "No call yet",
};

export const ROOMS: Record<Room, string> = { room: "Towns with room in the newsletter", full: "Towns with a full newsletter" };
const isRoom = (x: string): x is Room => x === "room" || x === "full";

const and = (list: string[]) => (list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`);

export function scopeText(s: Scope): string {
  const towns = s.towns === "all" ? "in every town" : s.towns === "room" ? "only in towns with room in the newsletter" : "only in towns with a full newsletter";
  if (s.jobs === "all") return towns;
  const out = JOB_KEYS.filter((j) => !s.jobs.includes(j));
  if (!s.jobs.length) return `${towns}, to nobody`;
  if (!out.length) return s.jobs.includes("unread") ? towns : `${towns}, not to buyers whose answer is unread`;
  return `${towns}, and not to ${and(out.map((j) => JOBS[j].short))} buyers`;
}

export function signupText(a: Analysis): string {
  const n = Math.round(a.signups.perMonth), p = a.signups.percent;
  return p === null ? `${whole(n)} buyers a month` : `${p < 0 ? "−" : "+"}${Math.abs(Math.round(p))}% new buyers`;
}

/** Why a part loses, taken from the billing rows and never assumed. */
export function lossText(a: Analysis, part: Room | Job, billing: Change["billing"]): string {
  const scope: Scope = isRoom(part) ? { towns: part, jobs: "all" } : { towns: "all", jobs: [part] };
  const s = splitMoney(a, scope), est = isRoom(part) ? a.rooms[part] : a.jobs[part];
  const who = isRoom(part) ? ROOMS[part] : `${cap(JOBS[part].short)} buyers`;
  let why = `${who} lose ${money(-est.mean)} a year.`;
  const other = Math.min(s.existing, s.otherProducts);
  if (other < 0 && s.existing === other) why += ` Businesses already paying there bring in ${money(-s.existing)} less.`;
  else if (other < 0) why += ` They spend ${money(-s.otherProducts)} less on other products.`;
  if (!isRoom(part)) {
    const stay = a.stays[part].change;
    if (stay.bought >= 20 && stay.stayed / stay.bought < 0.4) why += ` Only ${percent(stay.stayed, stay.bought)} ${billing === "monthly" ? "pay a second month" : "buy again the next month"}: they need it once, so sell it to them once.`;
  }
  return why;
}
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

export function reasons(a: Analysis, change: Change, rules: Rules): string[] {
  const { call } = a, e = a.whole, out: string[] = [];
  const losing = call.losing.map((p) => lossText(a, p, change.billing));
  switch (call.kind) {
    case "no-call":
      return a.faults.filter((f) => f.blocks).map((f) => f.text);
    case "ship":
      out.push(`Change towns keep ${money(e.mean)} a year more than their holdout towns, and even the low end of the range is above zero.`);
      if (change.ask === "drop") out.push(a.parts.existing > a.parts.newBuyers ? "The team wants to drop it because it brings no signups. The gain is in businesses that go on paying." : "The team wants to drop it. The billing says keep it.");
      break;
    case "ship-part":
      out.push(`This rollout is worth ${money(call.value)} a year (${range(call.estimate)}). Shipped everywhere it would be ${signed(e.mean)}.`, ...losing);
      break;
    case "stop":
      out.push(e.state === "loss" ? `Change towns keep ${money(-e.mean)} a year less than their holdout towns, and even the high end of the range is below zero.` : `Even the high end of the range, ${signed(e.hi)}, is under the ${money(rules.minWin)} you call worth shipping.`);
      if (a.signups.perMonth > 0) out.push(e.mean < 0 ? "The signups are real. They cost more than they bring." : "The signups are real, but they bring too little.");
      out.push(...losing.slice(0, 2));
      break;
    default: {
      const has = a.whole.pairs, need = call.pairsNeeded, small = e.state === "win";
      out.push(small ? `It makes money, but the best estimate of ${money(e.mean)} is under the ${money(rules.minWin)} you call worth shipping.` : `It could be anything from ${range(e)} a year.`);
      if (losing.length) out.push(...losing, "Take it out there now.");
      if (small) out.push(`The range goes up to ${money(e.hi)}, so a longer test could still get there.`);
      else if (!a.jobsOpen && a.hasAnswers) out.push(`The split by buyer is still shut: ${Math.round(a.unreadShare * 100)}% of the money comes from buyers whose checkout answer is unclear.`);
      else if (need === null) out.push("Set a smallest win worth shipping to see how many towns would settle it.");
      else if (call.kind === "cannot-tell") out.push(`Seeing a win of ${money(rules.minWin)} takes ${whole(need)} pairs, and ${whole(rules.networkTowns)} towns only make ${whole(rules.networkTowns / 2)}. Stop waiting for data and decide on what it costs to keep.`);
      else out.push(need > has ? `Seeing a win of ${money(rules.minWin)} takes ${whole(need)} pairs. This test has ${has}: add ${whole(need - has)} or drop it.` : `The test has the ${whole(need)} pairs it needs to see a win of ${money(rules.minWin)}. Give it one more month.`);
    }
  }
  return out;
}

export const lateLabel = (date: string) => `Load the ${monthName(date.slice(0, 7))} refunds`;
export const readLabel = (n: number) => `Read ${n} unclear answer${n === 1 ? "" : "s"}`;

export interface Approval { kind: Analysis["call"]["kind"]; scope: Scope; value: number; own: boolean }

export const actionText = (kind: Approval["kind"], scope: Scope) =>
  kind === "ship" || kind === "ship-part" ? `Ship ${scopeText(scope)}` : kind === "stop" ? "Stop and take it out of the test towns" : CALLS[kind];

export function note(a: Analysis, change: Change, rules: Rules, approval: Approval | undefined): string {
  const kind = approval?.kind ?? a.call.kind, scope = approval?.scope ?? a.call.scope, ships = kind === "ship" || kind === "ship-part";
  const part = scope.towns === "all" ? 1 : a.rooms[scope.towns].pairs / Math.max(1, a.whole.pairs), towns = Math.round(rules.networkTowns * part);
  const lines = [`${change.name}: ${actionText(kind, scope)}.`, "", `Signups against the holdout: ${signupText(a)}.`];
  if (kind !== "no-call") lines.push(`Money kept against the holdout, everywhere: ${signed(a.whole.mean)} a year (${range(a.whole)}, ${rules.confidence}% range, ${a.whole.pairs} town pairs).`);
  lines.push("", ...(approval?.own ? [`This is my own rollout, worth ${signed(approval.value)} a year. The desk says: ${actionText(a.call.kind, a.call.scope)}.`] : []), ...reasons(a, change, rules));
  if (ships) {
    const held = Math.max(1, Math.round(towns / 10));
    lines.push("", `Ship to ${whole(towns - held)} towns and keep ${whole(held)} out for another three months, so we can see whether the gain lasts.`);
  }
  return lines.join("\n");
}

export const partName = (p: JobOrUnread | Room) => (p === "unread" ? "Answer not read yet" : isRoom(p) ? ROOMS[p] : JOBS[p].name);
