const DAY = 86_400_000;
const day = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / DAY;

export type Line = { cents: number; start: string; end: string };

export const isDate = (iso: unknown): iso is string => {
  if (typeof iso !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return false;
  const n = day(iso);
  return Number.isFinite(n) && new Date(n * DAY).toISOString().slice(0, 10) === iso;
};

export const daysIn = (start: string, end: string): number => day(end) - day(start) + 1;

export const monthEnd = (month: string): string => {
  const [y, m] = month.split('-').map(Number) as [number, number];
  return new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10);
};

export const nextMonth = (month: string): string => new Date((day(monthEnd(month)) + 1) * DAY).toISOString().slice(0, 7);

export const monthsBetween = (first: string, last: string): string[] => {
  const out: string[] = [];
  for (let m = first; m <= last; m = nextMonth(m)) out.push(m);
  return out;
};

export const prorate = (o: { seats: number; seatPriceCents: number; effective: string; start: string; end: string }) => {
  const days = daysIn(o.effective, o.end);
  const termDays = daysIn(o.start, o.end);
  return { days, termDays, cents: Math.round((o.seats * o.seatPriceCents * days) / termDays) };
};

/** Rounds the running total, not each month, so the months always add up to the contract line. */
export const earnedThrough = (line: Line, date: string): number => {
  if (date < line.start) return 0;
  if (date >= line.end) return line.cents;
  return Math.round((line.cents * daysIn(line.start, date)) / daysIn(line.start, line.end));
};

export const earnedInMonth = (line: Line, month: string): number => {
  const end = monthEnd(month);
  const before = new Date((day(`${month}-01`) - 1) * DAY).toISOString().slice(0, 10);
  return earnedThrough(line, end) - earnedThrough(line, before);
};
