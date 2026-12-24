export interface CallbackPlan {
  number: string;
  notBefore: number;
  triesLeft: number;
  state: "planned" | "reached" | "given up";
}

export const OPENS_AT_HOUR = 8;
export const CLOSES_AT_HOUR = 20;
export const CALLBACK_TRIES = 3;
export const RETRY_AFTER_MS = 1_800_000;

const HOUR_MS = 3_600_000;
const DAY_MS = 24 * HOUR_MS;

export function hourOf(now: number): number {
  return Math.floor((now % DAY_MS) / HOUR_MS);
}

export function isOpen(now: number): boolean {
  const hour = hourOf(now);
  return hour >= OPENS_AT_HOUR && hour < CLOSES_AT_HOUR;
}

export function nextOpening(now: number): number {
  const midnight = now - (now % DAY_MS);
  const today = midnight + OPENS_AT_HOUR * HOUR_MS;
  return now < today ? today : today + DAY_MS;
}

export function planCallback(number: string, now: number): CallbackPlan {
  return { number, notBefore: isOpen(now) ? now : nextOpening(now), triesLeft: CALLBACK_TRIES, state: "planned" };
}

export function afterTry(plan: CallbackPlan, reached: boolean, now: number): CallbackPlan {
  if (reached) return { ...plan, state: "reached" };
  const triesLeft = plan.triesLeft - 1;
  if (triesLeft <= 0) return { ...plan, triesLeft, state: "given up" };
  const later = now + RETRY_AFTER_MS;
  return { ...plan, triesLeft, notBefore: isOpen(later) ? later : nextOpening(later) };
}
