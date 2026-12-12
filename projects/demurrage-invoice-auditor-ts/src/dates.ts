const DAY_MS = 86_400_000;

export const toMs = (s: string): number => Date.parse(`${s}T00:00:00Z`);
export const iso = (ms: number): string => new Date(ms).toISOString().slice(0, 10);
export const addDays = (s: string, n: number): string => iso(toMs(s) + n * DAY_MS);
export const diffDays = (a: string, b: string): number => Math.round((toMs(a) - toMs(b)) / DAY_MS);
export const isWeekday = (s: string): boolean => {
  const w = new Date(toMs(s)).getUTCDay();
  return w > 0 && w < 6;
};
export const validIso = (s: string): boolean => /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(toMs(s)) && iso(toMs(s)) === s;

export function days(a: string, b: string): string[] {
  const out: string[] = [];
  for (let d = a; d <= b; d = addDays(d, 1)) out.push(d);
  return out;
}
