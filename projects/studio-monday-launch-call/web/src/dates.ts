const DAY = 86_400_000;
const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const DAYS = "Sun Mon Tue Wed Thu Fri Sat".split(" ");

const ms = (iso: string) => Date.parse(`${iso}T00:00:00Z`);
const iso = (t: number) => new Date(t).toISOString().slice(0, 10);

export const isDate = (s: string) => /^20\d\d-\d\d-\d\d$/.test(s) && !Number.isNaN(ms(s)) && iso(ms(s)) === s;
export const isMonday = (s: string) => isDate(s) && new Date(ms(s)).getUTCDay() === 1;
export const addDays = (s: string, n: number) => iso(ms(s) + n * DAY);
export const daysBetween = (a: string, b: string) => Math.round((ms(b) - ms(a)) / DAY);

/** The date n working days after a Monday. */
export const addWorkdays = (monday: string, n: number) => addDays(monday, Math.floor(n / 5) * 7 + (n % 5));

export const weeksLate = (promised: string, launch: string) => Math.max(0, Math.ceil(daysBetween(promised, launch) / 7));

export function say(s: string, weekday = false): string {
  const d = new Date(ms(s));
  return `${weekday ? `${DAYS[d.getUTCDay()]} ` : ""}${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;
}
