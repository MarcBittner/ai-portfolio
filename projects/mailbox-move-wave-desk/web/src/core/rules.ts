import type { Estate, Link, Right } from "./estate";

export type Path = "separate" | "hybrid";
export type Effect = "stops" | "step" | "works";

export interface Blackout {
  department: string;
  weekend: number;
}
export interface Config {
  path: Path;
  /** People the support desk can take on the Monday after the first weekend, and after each later one. */
  pilot: number;
  later: number;
  weekends: number;
  blackouts: Blackout[];
  /** Pairs of addresses a person has said must move on the same weekend. */
  together: [string, string][];
  /** Mailboxes already moved, and the weekend they moved. */
  done: Record<string, number>;
  /** The first weekend that has not happened yet. */
  next: number;
  /** Mailboxes held back on a move night, and the first weekend they may use. */
  notBefore: Record<string, number>;
}
export type Waves = Record<string, number>;

export const WORKDAYS_PER_WEEK = 5;
/** Working days in the 90-day audit window. */
export const WORKDAYS_IN_WINDOW = 64;
/** What one manual fix costs, in lost access-days: about two hours for the person and the support desk. */
export const STEP_COST = 0.25;
/** What it costs to tell one person their move is off, in lost access-days. */
export const HOLD_COST = 1;
/** What booking one more weekend costs, in lost access-days: two people of the move crew for a week. */
export const EXTRA_WEEKEND_COST = 10;
export const ITEM_LIMIT_MB = 150;
export const UNLICENSED_SHARED_GB = 50;

export const PATHS: Record<Path, { label: string; rights: Record<Right, { effect: Effect; text: string }> }> = {
  separate: {
    label: "Two tenants (for example commercial to GCC High)",
    rights: {
      FullAccess: { effect: "stops", text: "Cannot open the mailbox" },
      SendAs: { effect: "stops", text: "Cannot send as it" },
      SendOnBehalf: { effect: "stops", text: "Cannot send on behalf of it" },
      Calendar: { effect: "stops", text: "Sees free/busy only" },
    },
  },
  hybrid: {
    label: "On-premises Exchange to one tenant (hybrid)",
    rights: {
      FullAccess: { effect: "step", text: "Opens, but must be added to Outlook by hand" },
      SendAs: { effect: "step", text: "Works after the right is added on both sides" },
      SendOnBehalf: { effect: "works", text: "Works when directory sync carries it" },
      Calendar: { effect: "step", text: "Can drop to free/busy: test the pair first" },
    },
  },
};

/** Share of working days this person uses the mailbox. Unused access keeps a small weight so ties fall towards keeping it. */
export function rate(link: Link): number {
  if (link.days === null) return 1;
  return Math.min(1, Math.max(0.2, link.days) / WORKDAYS_IN_WINDOW);
}

export function weights(link: Link, path: Path): { perWeek: number; once: number } {
  const effects = link.rights.map((r) => PATHS[path].rights[r].effect);
  return {
    perWeek: effects.includes("stops") ? rate(link) * WORKDAYS_PER_WEEK : 0,
    once: effects.filter((e) => e === "step").length * STEP_COST,
  };
}

/** Lost access-days when the two ends move `gap` weekends apart. */
export function splitCost(link: Link, path: Path, gap: number): number {
  if (gap === 0) return 0;
  const w = weights(link, path);
  return w.perWeek * Math.abs(gap) + w.once;
}

export const capacity = (cfg: Config, weekend: number) => (weekend === 1 ? cfg.pilot : cfg.later);

/** A first weekend with a handful of people proves nothing, so it must be at least three quarters full. */
export function pilotFloor(estate: Estate, cfg: Config): number {
  if (cfg.next > 1 || cfg.weekends < 2) return 0;
  return Math.ceil(Math.min(cfg.pilot, estate.mailboxes.filter((m) => m.kind === "User").length / cfg.weekends) * 0.75);
}

export interface Split {
  link: Link;
  from: number;
  until: number;
  cost: number;
  stops: boolean;
}
export interface Review {
  splits: Split[];
  cost: number;
  /** People who lose a mailbox they used in the audit window. */
  people: string[];
  weekends: {
    weekend: number;
    people: number;
    mailboxes: string[];
    sizeGB: number;
    /** Splits open on the Monday after this weekend. */
    monday: Split[];
    lockedOut: string[];
  }[];
  broken: string[];
}

const inUse = (l: Link) => l.days === null || l.days > 0;

export function review(estate: Estate, cfg: Config, waves: Waves): Review {
  const splits: Split[] = [];
  for (const link of estate.links) {
    const a = waves[link.person], b = waves[link.mailbox];
    if (a === b) continue;
    splits.push({
      link, from: Math.min(a, b), until: Math.max(a, b), cost: splitCost(link, cfg.path, a - b),
      stops: weights(link, cfg.path).perWeek > 0,
    });
  }
  splits.sort((x, y) => y.cost - x.cost || (x.link.person + x.link.mailbox < y.link.person + y.link.mailbox ? -1 : 1));
  const lost = (list: Split[]) => [...new Set(list.filter((s) => s.stops && inUse(s.link)).map((s) => s.link.person))].sort();
  const last = Math.max(cfg.weekends, ...Object.values(waves));
  const weekends = Array.from({ length: last }, (_, i) => {
    const weekend = i + 1;
    const here = estate.mailboxes.filter((m) => waves[m.address] === weekend);
    const monday = splits.filter((s) => s.from <= weekend && weekend < s.until);
    return {
      weekend, monday, lockedOut: lost(monday), mailboxes: here.map((m) => m.address),
      people: here.filter((m) => m.kind === "User").length, sizeGB: here.reduce((s, m) => s + m.sizeGB, 0),
    };
  });
  const broken: string[] = [];
  const floor = pilotFloor(estate, cfg);
  if (weekends[0].people < floor) broken.push(`The first weekend moves only ${weekends[0].people} people. A pilot needs at least ${floor} to prove anything.`);
  for (const w of weekends) {
    if (w.weekend < cfg.next) continue;
    if (w.people > capacity(cfg, w.weekend)) broken.push(`Weekend ${w.weekend} moves ${w.people} people; the support desk can take ${capacity(cfg, w.weekend)}.`);
  }
  for (const b of cfg.blackouts) {
    const n = estate.mailboxes.filter((m) => m.department === b.department && waves[m.address] === b.weekend && !(m.address in cfg.done)).length;
    if (n) broken.push(`${b.department} may not move on weekend ${b.weekend}, but ${n} of its mailboxes do.`);
  }
  if (last > cfg.weekends) broken.push(`The plan runs to weekend ${last}, but only ${cfg.weekends} are booked.`);
  return { splits, cost: splits.reduce((s, x) => s + x.cost, 0), people: lost(splits), weekends, broken };
}
