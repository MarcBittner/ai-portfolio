/** The calendar date a clock on the wall shows in this time zone, as YYYY-MM-DD. */
export const localDate = (at: Date, timeZone: string) =>
  new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(at);

/** Someone born on 29 February turns 18 on 1 March: the 18th year after a leap year has no 29 February. */
export function eighteenthBirthday(bornOn: string): string {
  const [year, month, day] = bornOn.split('-').map(Number) as [number, number, number];
  const date = new Date(Date.UTC(year + 18, month - 1, day));
  return date.toISOString().slice(0, 10);
}

export const isEighteen = (bornOn: string, timeZone: string, now: Date) => localDate(now, timeZone) >= eighteenthBirthday(bornOn);

/** Weekends are skipped. Bank holidays are not known here. */
export function addBankingDays(from: Date, days: number): Date {
  const d = new Date(from);
  while (days > 0) {
    d.setUTCDate(d.getUTCDate() + 1);
    if (d.getUTCDay() !== 0 && d.getUTCDay() !== 6) days--;
  }
  return d;
}
