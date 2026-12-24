import { ENOUGH, outcome, scope } from "./analyse";
import { dayOf } from "./dates";
import { random } from "./random";
import type { Settings, Study } from "./types";

export interface SourceGroup {
  source: string;
  flagged: number;
  unflagged: number;
  flaggedHours: number;
  unflaggedHours: number;
  enough: boolean;
}
export interface Sooner {
  /** First and last day compared: the whole log, longer than the window the share is counted over. */
  from: number;
  to: number;
  groups: SourceGroup[];
  rawFlagged: number;
  rawUnflagged: number;
  rawSaving: number;
  saving: number;
  /** How often shuffled flags show a saving at least this big. */
  chance: number;
  holds: boolean;
}

export const SHUFFLES = 200;
const median = (v: number[]) => {
  const s = Float64Array.from(v).sort(), m = s.length >> 1;
  return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : 0;
};

/**
 * Emergency patients are flagged more often and reported first anyway, so flagged and unflagged studies are
 * compared only within the same referral source. Both sides had their result before the report was signed.
 */
export function flaggedSooner(all: Study[], settings: Settings): Sooner {
  const place = scope(settings);
  const list = all.filter((s) => s.signed !== null && place(s) === "in" && ["used", "not_opened"].includes(outcome(s)));
  const hours = (s: Study) => (s.signed! - s.acquired) / 60;
  const by = (urgent: boolean) => list.filter((s) => s.urgent === urgent).map(hours);
  const rawFlagged = median(by(true)), rawUnflagged = median(by(false));

  const sources = [...new Set(list.map((s) => s.source))].sort();
  const split = sources.map((source) => {
    const own = list.filter((s) => s.source === source).sort((a, b) => Number(b.urgent) - Number(a.urgent));
    return { source, times: own.map(hours), flagged: own.filter((s) => s.urgent).length };
  });
  const groups = split.map(({ source, times, flagged }) => ({
    source, flagged, unflagged: times.length - flagged, flaggedHours: median(times.slice(0, flagged)),
    unflaggedHours: median(times.slice(flagged)), enough: flagged >= ENOUGH && times.length - flagged >= ENOUGH,
  }));
  const usable = split.filter((_, i) => groups[i].enough);
  const savingOf = (arms: { times: number[]; flagged: number }[]) => {
    let f = 0, u = 0;
    for (const a of arms) {
      f += a.flagged * median(a.times.slice(0, a.flagged));
      u += a.flagged * median(a.times.slice(a.flagged));
    }
    return u ? 1 - f / u : 0;
  };
  const saving = savingOf(usable);
  let chance = 1;
  if (saving >= 0.1) {
    const rand = random(7);
    let asBig = 0;
    for (let k = 0; k < SHUFFLES; k++) {
      const mixed = usable.map(({ times, flagged }) => {
        const t = [...times];
        for (let i = t.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); [t[i], t[j]] = [t[j], t[i]]; }
        return { times: t, flagged };
      });
      if (savingOf(mixed) >= saving) asBig++;
    }
    chance = asBig / SHUFFLES;
  }
  const against = groups.some((g) => g.enough && g.flaggedHours > g.unflaggedHours);
  const days = list.map((s) => dayOf(s.acquired));
  return { groups, from: days.reduce((m, d) => Math.min(m, d), Infinity), to: days.reduce((m, d) => Math.max(m, d), 0), rawFlagged, rawUnflagged, rawSaving: rawUnflagged ? 1 - rawFlagged / rawUnflagged : 0, saving, chance,
    holds: usable.length > 0 && saving >= 0.1 && chance <= 0.05 && !against };
}
