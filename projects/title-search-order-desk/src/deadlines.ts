export const ZONE = "America/New_York";

export function isBusinessDay(d: Temporal.PlainDate): boolean {
  return d.dayOfWeek <= 5;
}

export function businessDaysBefore(date: Temporal.PlainDate, n: number): Temporal.PlainDate {
  let d = date;
  for (let left = n; left > 0; ) {
    d = d.subtract({ days: 1 });
    if (isBusinessDay(d)) left--;
  }
  return d;
}

/** The commitment is due at 5 pm Eastern, three business days before closing. */
export function commitmentDue(closingDate: string): Temporal.ZonedDateTime {
  return businessDaysBefore(Temporal.PlainDate.from(closingDate), 3).toZonedDateTime({
    timeZone: ZONE,
    plainTime: "17:00",
  });
}

export function closingDateFrom(now: Temporal.Instant, daysOut: number): string {
  let d = now.toZonedDateTimeISO(ZONE).toPlainDate().add({ days: daysOut });
  while (!isBusinessDay(d)) d = d.add({ days: 1 });
  return d.toString();
}
