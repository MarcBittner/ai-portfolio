import { CRAFTS, REVIEWERS } from "./types.ts";

export const HORIZON = 52;
/** Weeks for which a person checks a part before the check is up for review. */
export const CHECK_WEEKS = 8;
const N = CRAFTS.length;

export interface Load {
  /** Test rounds until every part in scope is at its bar. Infinity when one is stuck: the team then keeps trying. */
  rounds: number;
  /** Weeks one round takes with all its people. */
  roundWeeks: number;
  /** Days a week of each craft at that pace. */
  need: number[];
  prepWeeks: number;
  prepNeed: number[];
  approvalDays: number;
  /** Reviewer days a week from the launch on. */
  checkDays: number;
}

export interface Run {
  /** Working days from the Monday to the launch, or null. */
  launch: number | null;
  /** Weeks lost to each craft. */
  waited: number[];
  /** Days used of each craft, week by week. */
  used: number[][];
}

/** Working weeks, people given in the order of the list. Whoever is behind gets what is left. */
export function simulate(loads: Load[], crew: (week: number) => number[], trace = false) {
  const left = loads.map((l) => [l.rounds * l.roundWeeks, l.prepWeeks]);
  const runs: Run[] = loads.map(() => ({ launch: null, waited: new Array<number>(N).fill(0), used: [] }));
  let shortOfReviewers = false;
  let open = 0;
  const finish = (i: number, at: number) => {
    runs[i].launch = Math.ceil(at * 5 - 1e-6) + loads[i].approvalDays;
    open -= 1;
  };
  loads.forEach((l, i) => {
    if (l.rounds === Infinity) return;
    open += 1;
    if (left[i][0] + left[i][1] < 1e-9) finish(i, 0);
  });
  for (let week = 0; week < HORIZON; week++) {
    const free = crew(week).slice();
    let checking = false;
    const check = (i: number) => {
      const at = runs[i].launch;
      if (at === null || !loads[i].checkDays) return;
      const from = Math.floor(at / 5);
      if (week < from + CHECK_WEEKS) checking = true;
      if (week < from || week >= from + CHECK_WEEKS) return;
      if (loads[i].checkDays > free[REVIEWERS] + 1e-9) shortOfReviewers = true;
      free[REVIEWERS] = Math.max(0, free[REVIEWERS] - loads[i].checkDays);
    };
    loads.forEach((_, i) => check(i));
    if (!open && !checking) break;
    loads.forEach((l, i) => {
      if (runs[i].launch !== null) return;
      const used = trace ? new Array<number>(N).fill(0) : null;
      let time = 1;
      for (const stage of [0, 1]) {
        if (left[i][stage] < 1e-9) continue;
        const need = stage ? l.prepNeed : l.need;
        let pace = 1;
        let short = -1;
        for (let c = 0; c < N; c++) {
          if (need[c] > 0 && free[c] < need[c] * time * pace - 1e-9) {
            pace = Math.max(0, free[c]) / (need[c] * time);
            short = c;
          }
        }
        const done = Math.min(left[i][stage], pace * time);
        const spent = pace > 1e-9 ? done / pace : time;
        for (let c = 0; c < N; c++) {
          free[c] -= need[c] * done;
          if (used) used[c] += need[c] * done;
        }
        if (short >= 0) runs[i].waited[short] += spent - done;
        left[i][stage] -= done;
        time -= spent;
        if (left[i][stage] > 1e-9 || time < 1e-9) break;
      }
      if (used) runs[i].used[week] = used;
      if (left[i][0] + left[i][1] < 1e-9) {
        finish(i, week + 1 - Math.max(0, time));
        check(i);
      }
    });
  }
  return { runs, shortOfReviewers };
}
