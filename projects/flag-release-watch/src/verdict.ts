import type { Arm, Health } from "./types";

export const MIN_USERS = 100;
const Z_BROKEN = 2.58;
// The screen re-tests every second, so chance alone would cross Z_BROKEN now and then without a minimum gap.
const MIN_GAP = 0.02;

/** One-sided two-proportion z score: how sure we are that `on` errors more often than `off`. */
export function zScore(on: Arm, off: Arm): number {
  if (!on.users || !off.users) return 0;
  const pooled = (on.errored + off.errored) / (on.users + off.users);
  const se = Math.sqrt(pooled * (1 - pooled) * (1 / on.users + 1 / off.users));
  return se ? (on.errored / on.users - off.errored / off.users) / se : 0;
}

const pct = (n: number, d: number) => `${d ? ((100 * n) / d).toFixed(1) : "0.0"}%`;

export function judge(on: Arm, off: Arm): { health: Health; healthText: string; usageText: string } {
  const usageText = on.users
    ? `${on.used} of ${on.users} users who saw it used it (${pct(on.used, on.users)}) in the last minute.`
    : "Nobody has seen it in the last minute.";
  if (on.users < MIN_USERS || off.users < MIN_USERS) {
    return {
      health: "waiting",
      healthText: `Not enough data to say: ${on.users} users with it, ${off.users} without. Needs ${MIN_USERS} of each.`,
      usageText,
    };
  }
  const rates = `${pct(on.errored, on.users)} of users with it hit an error, ${pct(off.errored, off.users)} without`;
  return zScore(on, off) > Z_BROKEN && on.errored / on.users - off.errored / off.users > MIN_GAP
    ? { health: "broken", healthText: `Yes, something broke: ${rates}.`, usageText }
    : { health: "healthy", healthText: `No sign of breakage: ${rates}.`, usageText };
}
