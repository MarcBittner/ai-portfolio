import { BLOCKERS, DAYS_LEFT } from "./data";
import type { Blocker, Decision, Line, Plan, Ranked } from "./types";

const behindDays = (b: Blocker) => b.behind.reduce((sum, f) => sum + f.days, 0);

/** Open blockers, most value per hour of the manager's time first. */
export function rank(open: Blocker[]): Ranked[] {
  return open
    .map((blocker) => {
      const daysBehind = behindDays(blocker);
      return { blocker, daysBehind, score: Math.round((blocker.firms * (1 + daysBehind)) / blocker.yourHours) };
    })
    .sort((a, b) => b.score - a.score);
}

export function plan(decisions: Decision[], blockers: Blocker[] = BLOCKERS): Plan {
  const free = new Map<string, number>();
  const load = new Map<string, number>();
  const lines: Line[] = [];
  let firmsCovered = 0;
  let firmsAtRisk = 0;
  let debtDays = 0;

  const book = (engineer: string, days: number, notBefore: number) => {
    const end = Math.max(free.get(engineer) ?? 0, notBefore) + days;
    free.set(engineer, end);
    load.set(engineer, (load.get(engineer) ?? 0) + days);
    return end;
  };

  // Fixes are booked before any follow-on work, so nobody starts new work ahead of their own blocker.
  const fixes = rank(blockers).map(({ blocker }) => {
    const chosen = decisions.find((d) => d.blockerId === blocker.id);
    const option = blocker.options.find((o) => o.id === chosen?.optionId);
    if (!option) {
      firmsAtRisk += blocker.firms;
      lines.push({ task: blocker.title, engineer: blocker.engineer, days: 0, finishDay: null, ships: false });
      return { blocker, end: null };
    }
    const end = book(blocker.engineer, option.days, 0);
    const ships = end <= DAYS_LEFT;
    if (ships) firmsCovered += blocker.firms;
    else firmsAtRisk += blocker.firms;
    debtDays += option.debtDays;
    lines.push({ task: blocker.title, engineer: blocker.engineer, days: option.days, finishDay: end, ships });
    return { blocker, end };
  });

  for (const { blocker, end } of fixes) {
    for (const f of blocker.behind) {
      const done = end === null ? null : book(f.engineer, f.days, end);
      lines.push({ task: f.task, engineer: f.engineer, days: f.days, finishDay: done, ships: done !== null && done <= DAYS_LEFT });
    }
  }

  return {
    daysLeft: DAYS_LEFT,
    lines,
    load: [...load].map(([engineer, days]) => ({ engineer, days })),
    firmsCovered,
    firmsAtRisk,
    debtDays,
  };
}
