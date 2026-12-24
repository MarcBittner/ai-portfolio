import { FIRST_API_VERSION, FIXES, TRIGGER_BIT, fixesIn, maskOf } from "./fixes.ts";
import type { Fix } from "./fixes.ts";
import type { Outcome, Phone, Settings, TapeEntry, WeddingEvidence } from "./types.ts";

const DAY = 86_400_000;
export const daysBetween = (from: string, to: string): number => Math.round((Date.parse(to) - Date.parse(from)) / DAY);
export const addDays = (date: string, days: number): string =>
  new Date(Date.parse(date) + days * DAY).toISOString().slice(0, 10);

/** The working days a plan covers, as offsets from the export's date: this one if it is one, and the next. Six in all. */
export function moveDays(asOf: string): number[] {
  const days: number[] = [];
  for (let d = 0; days.length < 6; d++) if (new Date(addDays(asOf, d)).getUTCDay() % 6) days.push(d);
  return days;
}
/** The last of these days in words: "next Monday" for a Monday. */
export const horizon = (asOf: string): string =>
  `next ${new Date(addDays(asOf, moveDays(asOf).at(-1)!)).toLocaleDateString("en-GB", { weekday: "long", timeZone: "UTC" })}`;

export const outcome = (w: WeddingEvidence, mask: number): Outcome => w.outcomes[w.byMask[mask]!]!;
export const isClean = (w: WeddingEvidence, mask: number): boolean => {
  const o = outcome(w, mask);
  return o.differences.length === 0 && o.headcount === w.headcount;
};

export const writesDirect = (phone: Phone): boolean => Number.parseInt(phone.app, 10) < FIRST_API_VERSION;

export type Rules = Pick<Settings, "freezeDays" | "phoneWindow">;

/** Old phones that were online inside the window, so more direct writes must be expected. */
export const activeOldPhones = (w: WeddingEvidence, today: string, rules: Rules): Phone[] =>
  w.phones.filter((p) => writesDirect(p) && daysBetween(p.lastSeen, today) <= rules.phoneWindow);

/** Old phones outside the window. They are the risk that stays after a move. */
export const silentOldPhones = (w: WeddingEvidence, today: string, rules: Rules): Phone[] =>
  w.phones.filter((p) => writesDirect(p) && daysBetween(p.lastSeen, today) > rules.phoneWindow);

export const isFrozen = (w: WeddingEvidence, today: string, rules: Rules): boolean => {
  const left = daysBetween(today, w.date);
  return left >= 0 && left < rules.freezeDays;
};

export type Blocker = "moved" | "frozen" | "different" | "old-phone";

/** Every reason this wedding may not move on `today` with the fixes in `mask` live. Empty means it may. */
export function blockers(w: WeddingEvidence, today: string, mask: number, rules: Rules): Blocker[] {
  if (w.store === "postgres") return ["moved"];
  const found: Blocker[] = [];
  if (isFrozen(w, today, rules)) found.push("frozen");
  if (!isClean(w, mask)) found.push("different");
  if (!(mask & TRIGGER_BIT) && activeOldPhones(w, today, rules).length) found.push("old-phone");
  return found;
}

/** Weddings still on Firebase that match today and would stop matching if `next` went live. */
export const brokenBy = (weddings: WeddingEvidence[], live: number, next: number): WeddingEvidence[] =>
  weddings.filter((w) => w.store === "firebase" && isClean(w, live) && !isClean(w, next));

const daysOf = (mask: number, live: number, settings: Settings): number =>
  fixesIn(mask & ~live).reduce((sum, f) => sum + settings.fixDays[f.id], 0);

/** The cheapest set of fixes, on top of those live, for which `good` holds. Null when none does. */
export function cheapest(live: number, settings: Settings, good: (mask: number) => boolean): Fix[] | null {
  let best: number | null = null;
  for (let mask = 0; mask < 1 << FIXES.length; mask++) {
    if ((mask & live) !== live || !good(mask)) continue;
    if (best === null || daysOf(mask, live, settings) < daysOf(best, live, settings)) best = mask;
  }
  return best === null ? null : fixesIn(best & ~live);
}

export const fixesNeeded = (w: WeddingEvidence, today: string, live: number, settings: Settings): Fix[] | null =>
  cheapest(live, settings, (mask) =>
    isClean(w, mask) && (!!(mask & TRIGGER_BIT) || activeOldPhones(w, today, settings).length === 0));

/** Each of these fixes alone stops a repeated change from being counted again. */
const COUNTED_ONCE = maskOf(["compare", "ledger", "count"]);

const clock = (updateTime: string): string =>
  updateTime.startsWith("9999") ? "an unknown time" : `${updateTime.slice(5, 10)} ${updateTime.slice(11, 19)}`;

/** What went wrong, read from the order of the changes rather than guessed from the result. */
export function causes(w: WeddingEvidence, mask: number): string[] {
  const now = outcome(w, mask);
  const lines: string[] = [];
  const entries = (party: string): TapeEntry[] => w.tape.filter((e) => e.party === party);
  for (const d of now.differences) {
    const name = (d.firebase ?? d.postgres)!.name;
    const tape = entries(d.party);
    const direct = tape.find((e) => e.direct);
    const queued = tape.filter((e) => !e.direct);
    const last = queued.at(-1);
    const newest = queued.reduce<TapeEntry | undefined>((a, b) => (!a || b.updateTime > a.updateTime ? b : a), undefined);
    if (direct) {
      lines.push(`${name}: changed straight in Firebase at ${clock(direct.updateTime)}. The queue never carried it.`);
    } else if (last && newest && last.updateTime < newest.updateTime) {
      lines.push(newest.op === "delete"
        ? `${name}: deleted at ${clock(newest.updateTime)}. The change from ${clock(last.updateTime)} arrived after that and brought the party back.`
        : `${name}: the change from ${clock(last.updateTime)} arrived after the one from ${clock(newest.updateTime)} and overwrote it.`);
    } else {
      lines.push(`${name}: the queue does not explain this. The Firebase export may be older than the queue. Take a new export.`);
    }
  }
  const seen = new Set<string>();
  const seats = (p: TapeEntry["after"]): number => (p?.rsvp === "yes" ? p.seats : 0);
  const twice = w.tape.filter((e) => seen.size === seen.add(e.id).size && seats(e.after) !== seats(e.before));
  if (twice.length && !(mask & COUNTED_ONCE)) {
    lines.push(`${twice.length === 1 ? "One change was" : `${twice.length} changes were`} delivered twice, and the running headcount counted the seats twice.`);
  } else if (now.headcount !== w.headcount && now.differences.length === 0) {
    lines.push(mask & 1
      ? "Every party matches, but the running headcount is off. A late change was skipped, and its seats were skipped with it."
      : "Every party matches, but the running headcount is off. The queue lost or repeated a change.");
  }
  return lines;
}
