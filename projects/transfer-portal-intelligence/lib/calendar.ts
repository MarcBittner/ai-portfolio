import * as React from "react";

/** The invented season starts inside the window of the sport, so nobody is written to before he may be. */
const DAY1 = { football: Date.UTC(2027, 0, 5), basketball: Date.UTC(2027, 3, 7) };
export type CalendarSport = keyof typeof DAY1;
/** Names can still be posted two business days after the window closes; there the invented season ends. */
export const LAST_DAY = 11;

// One request shows one sport. ctx() says which, so a date does not have to carry it through every screen.
const here: () => { sport: CalendarSport } = typeof React.cache === "function" ? React.cache(() => ({ sport: "football" as CalendarSport })) : () => ({ sport: "football" });
export const setCalendar = (sport: CalendarSport) => { here().sport = sport; };
export function dayDate(day: number, sport: CalendarSport = here().sport): string {
  return new Date(DAY1[sport] + (day - 1) * 86400000).toISOString().slice(0, 10);
}
/** An entry from before the first day was filed on the day the window opened, not earlier. */
export const entryDate = (day: number, sport?: CalendarSport) => dayDate(Math.max(0, day), sport);
