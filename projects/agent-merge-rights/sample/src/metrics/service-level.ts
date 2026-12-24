export interface CallRecord {
  waitedMs: number;
  talkedMs: number;
  abandoned: boolean;
}

export type Health = "good" | "watch" | "bad";

export const ANSWER_TARGET_MS = 20_000;
export const SHORT_ABANDON_MS = 5_000;
export const GOOD_PERCENT = 80;
export const WATCH_PERCENT = 60;

export function answeredInTime(record: CallRecord): boolean {
  return !record.abandoned && record.waitedMs <= ANSWER_TARGET_MS;
}

export function counts(record: CallRecord): boolean {
  return !(record.abandoned && record.waitedMs < SHORT_ABANDON_MS);
}

export function serviceLevel(records: CallRecord[]): number {
  let total = 0;
  let inTime = 0;
  for (const record of records) {
    if (!counts(record)) continue;
    total += 1;
    if (answeredInTime(record)) inTime += 1;
  }
  if (total === 0) return 100;
  return (inTime / total) * 100;
}

export function abandonRate(records: CallRecord[]): number {
  const counted = records.filter(counts);
  if (counted.length === 0) return 0;
  const abandoned = counted.filter((record) => record.abandoned).length;
  return (abandoned / counted.length) * 100;
}

export function health(level: number): Health {
  if (level >= GOOD_PERCENT) return "good";
  if (level >= WATCH_PERCENT) return "watch";
  return "bad";
}
