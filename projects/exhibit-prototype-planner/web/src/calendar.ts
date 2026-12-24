import type { Day } from "./types";

const MS = 86_400_000;

export function parseDay(text: string): Day | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text.trim());
  if (!m) return null;
  const ms = Date.UTC(+m[1], +m[2] - 1, +m[3]);
  return new Date(ms).toISOString().slice(0, 10) === m[0] && +m[1] >= 2000 && +m[1] < 2100 ? ms / MS : null;
}

export const iso = (day: Day) => new Date(day * MS).toISOString().slice(0, 10);

const part = (options: Intl.DateTimeFormatOptions) => {
  const f = new Intl.DateTimeFormat("en-GB", { ...options, timeZone: "UTC" });
  return (day: Day) => f.format(day * MS);
};
const weekday = part({ weekday: "short" });
const dayMonth = part({ day: "numeric", month: "short" });
const year = part({ year: "numeric" });
export const show = (day: Day) => `${weekday(day)} ${dayMonth(day)}`;
export const showShort = dayMonth;
export const showYear = (day: Day) => `${show(day)} ${year(day)}`;

export class Calendar {
  private readonly days: Day[] = [];
  private readonly index: number[] = [];

  constructor(
    private readonly first: Day,
    last: Day,
    holidays: Day[],
  ) {
    const off = new Set(holidays);
    for (let day = first; day <= last; day++) {
      this.index.push(this.days.length);
      const dow = new Date(day * MS).getUTCDay();
      if (dow !== 0 && dow !== 6 && !off.has(day)) this.days.push(day);
    }
  }

  /** The first working day on or after `day`. */
  next(day: Day): Day {
    return this.days[this.index[day - this.first]];
  }

  /** The last working day on or before `day`. */
  previous(day: Day): Day {
    return this.days[this.index[day + 1 - this.first] - 1];
  }

  /** The morning after `work` working days that begin on or after `day`. */
  finish(day: Day, work: number): Day {
    return work ? this.days[this.index[day - this.first] + work - 1] + 1 : day;
  }

  /** The latest day to begin `work` working days so that they are done by the morning of `end`. */
  begin(end: Day, work: number): Day {
    return work ? this.days[this.index[end - this.first] - work] : end;
  }

  /** Working days from `from` up to, not including, `to`. */
  between(from: Day, to: Day): number {
    return this.index[to - this.first] - this.index[from - this.first];
  }
}
