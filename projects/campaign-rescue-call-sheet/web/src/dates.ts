const DAY = 86400000;

const parse = (iso: string) => Date.parse(`${iso}T00:00:00Z`);
const format = (ms: number) => new Date(ms).toISOString().slice(0, 10);
const weekend = (ms: number) => [0, 6].includes(new Date(ms).getUTCDay());

export const addDays = (iso: string, days: number) => format(parse(iso) + days * DAY);
export const daysBetween = (from: string, to: string) => Math.round((parse(to) - parse(from)) / DAY);

export function addWorkdays(iso: string, days: number): string {
  let ms = parse(iso);
  for (let left = days; left > 0;) {
    ms += DAY;
    if (!weekend(ms)) left--;
  }
  return format(ms);
}

/** The last working day from which `days` working days still end on or before `iso`. */
export function subWorkdays(iso: string, days: number): string {
  let ms = parse(iso);
  while (weekend(ms)) ms -= DAY;
  for (let left = days; left > 0;) {
    ms -= DAY;
    if (!weekend(ms)) left--;
  }
  return format(ms);
}

export const thisMonday = (now: Date) => {
  const local = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  return format(local - ((new Date(local).getUTCDay() + 6) % 7) * DAY);
};

export const isDate = (iso: string) => /^\d{4}-\d\d-\d\d$/.test(iso) && !Number.isNaN(parse(iso)) && format(parse(iso)) === iso;

export const showDate = (iso: string) =>
  new Date(parse(iso)).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" });
