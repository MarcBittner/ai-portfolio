export interface CallerSignals {
  numberKnown: boolean;
  numberHidden: boolean;
  callsToday: number;
  daysSinceLastCall: number;
  failedChecksThisWeek: number;
}

export type Check = "none" | "code" | "person";

export const MANY_CALLS = 5;
export const LONG_SILENCE_DAYS = 180;

export function riskPoints(signals: CallerSignals): number {
  let points = 0;
  if (!signals.numberKnown) points += 2;
  if (signals.numberHidden) points += 3;
  if (signals.callsToday > MANY_CALLS) points += 2;
  if (signals.daysSinceLastCall >= LONG_SILENCE_DAYS) points += 1;
  points += signals.failedChecksThisWeek * 2;
  return points;
}

export function requiredCheck(signals: CallerSignals, changesAccount: boolean): Check {
  const points = riskPoints(signals);
  if (points >= 6) return "person";
  if (points >= 2 || changesAccount) return "code";
  return "none";
}
