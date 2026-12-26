export const MILESTONES = [
  ["lock", "Trial database lock"],
  ["readout", "Trial result"],
  ["submission", "Drug application filed"],
  ["inspection", "Pre-approval inspection"],
  ["approval", "Approval decision"],
  ["launch", "Launch"],
  ["sox", "First SOX control tests"],
] as const;
export type MilestoneId = (typeof MILESTONES)[number][0];
export const milestoneName = (id: MilestoneId) => MILESTONES.find((m) => m[0] === id)![1];
/** The SOX date follows the fiscal year, so a trial delay does not move it. */
export const TRIAL_CHAIN: MilestoneId[] = ["lock", "readout", "submission", "inspection", "approval", "launch"];

export interface System {
  name: string;
  need: MilestoneId;
  /** Weeks before the milestone that the system must be live. */
  lead: number;
  /** Needed only when the trial succeeds. */
  gated: boolean;
  choose: number;
  build: number;
  validate: number;
  train: number;
  after: string[];
  license: number;
  services: number;
  /** Price of the right to cancel at the trial result; null when the vendor refuses. */
  exitFee: number | null;
  stopgap: string;
  stopgapCost: number;
  stopgapWeeks: number;
  loss: number;
}

export type Choice = "sign" | "exit" | "wait";

export interface Inputs {
  dates: Record<MilestoneId, string>;
  chance: number;
  seats: number;
  seatPrice: number;
  systems: System[];
  forced: Record<string, Choice>;
}

const DAY = 86_400_000;
const parse = (iso: string) => Date.parse(iso + "T00:00:00Z");
const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10);
export const addWeeks = (date: string, weeks: number) => iso(parse(date) + weeks * 7 * DAY);
export const daysBetween = (a: string, b: string) => Math.round((parse(b) - parse(a)) / DAY);
export function mondayOf(now: Date) {
  const ms = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  return iso(ms - ((new Date(ms).getUTCDay() + 6) % 7) * DAY);
}
export const slip = (dates: Inputs["dates"], weeks: number) =>
  Object.fromEntries(
    Object.entries(dates).map(([k, d]) => [k, TRIAL_CHAIN.includes(k as MilestoneId) ? addWeeks(d, weeks) : d]),
  ) as Inputs["dates"];

export const LIMITS = { systems: 14, weeks: 104, money: 1_000_000_000 };
const isDate = (d: string) => /^\d{4}-\d\d-\d\d$/.test(d) && !Number.isNaN(parse(d)) && iso(parse(d)) === d;

/** Every fault in plain words, so the reader can correct the list in one go. */
export function faults(x: Inputs, monday: string): string[] {
  const out: string[] = [];
  let earlier = "";
  for (const [id, label] of MILESTONES) {
    const d = x.dates[id];
    if (!isDate(d)) out.push(`${label}: enter a date.`);
    else if (Math.abs(daysBetween(monday, d)) > 7 * 520) out.push(`${label}: the date must be within ten years of today.`);
    else if (TRIAL_CHAIN.includes(id)) {
      if (earlier && d < x.dates[earlier as MilestoneId])
        out.push(`${label} cannot come before "${milestoneName(earlier as MilestoneId)}".`);
      earlier = id;
    }
  }
  if (!(x.chance >= 0 && x.chance <= 1)) out.push("Chance of success must be between 0 and 100%.");
  if (![1, 2, 3].includes(x.seats)) out.push("Validation leads must be 1, 2 or 3.");
  if (!(x.seatPrice >= 0 && x.seatPrice <= LIMITS.money)) out.push("The price of one more validation lead must be 0 or more.");
  if (!x.systems.length) out.push("The list has no systems.");
  if (x.systems.length > LIMITS.systems) out.push(`The list has ${x.systems.length} systems. The limit is ${LIMITS.systems}.`);
  const names = x.systems.map((s) => s.name);
  x.systems.forEach((s, i) => {
    const at = s.name || `System ${i + 1}`;
    if (!s.name) out.push(`${at}: enter a name.`);
    if (s.name.length > 60) out.push(`${at.slice(0, 40)}…: the name is longer than 60 characters.`);
    if (s.name && names.indexOf(s.name) !== i) out.push(`${at}: this name is used twice.`);
    if (!MILESTONES.some((m) => m[0] === s.need)) out.push(`${at}: "needed by" is not one of the dates above.`);
    const weeks = { "weeks before": s.lead, choose: s.choose, build: s.build, validate: s.validate, train: s.train, "stopgap weeks": s.stopgapWeeks };
    for (const [k, v] of Object.entries(weeks))
      if (!Number.isInteger(v) || v < 0 || v > LIMITS.weeks) out.push(`${at}: ${k} must be a whole number from 0 to ${LIMITS.weeks}.`);
    if (s.build + s.validate + s.train === 0) out.push(`${at}: build, validate and train are all 0 weeks.`);
    const money = { license: s.license, services: s.services, "exit fee": s.exitFee ?? 0, "stopgap per week": s.stopgapCost, "loss per week": s.loss };
    for (const [k, v] of Object.entries(money))
      if (!(v >= 0 && v <= LIMITS.money)) out.push(`${at}: ${k} must be an amount from 0 to 1 billion.`);
    for (const a of s.after)
      if (a === s.name) out.push(`${at}: a system cannot wait for itself.`);
      else if (!names.includes(a)) out.push(`${at}: "${a}" under "after" is not in the list.`);
  });
  if (!out.length && !topological(x.systems)) out.push("Some systems wait for each other in a circle. Remove one entry under \"after\".");
  return out;
}

/** Indexes with every system behind the ones it waits for, or null when they form a circle. */
export function topological(systems: System[]): number[] | null {
  const at = new Map(systems.map((s, i) => [s.name, i]));
  const done = new Set<number>();
  const order: number[] = [];
  while (order.length < systems.length) {
    const next = systems.findIndex((s, i) => !done.has(i) && s.after.every((a) => done.has(at.get(a)!)));
    if (next < 0) return null;
    done.add(next);
    order.push(next);
  }
  return order;
}
