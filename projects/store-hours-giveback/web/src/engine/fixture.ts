import type { Shift, Store } from "./types";

const all = [true, true, true, true, true, true, true];
const none = all.map(() => false);
export const crew = (start: number, end: number, people: number, days = [0, 1, 2, 3, 4, 5, 6]): Shift[] => days.map((day) => ({ day, start, end, people }));

/** Doors 10:00 to 18:00, staff from 08:00, one reader, 6,000 units: a count is 2 hours, 08:00 to 10:00 exactly. */
export const TINY: Store = {
  name: "Tiny", format: "Test", access: 16, lastOut: 38, open: 20, close: 36, sunday: { open: 20, close: 36 }, readers: 1,
  unitsOnHand: 6000, unitsSold: 0, deliveryUnits: 0, deliveryDays: none, deliveryAt: 20, onlineOrders: 10, cutoff: 32, visitors: 0,
  wage: 20, minShift: 8, drift: 1, stockroom: 1, noticeDays: 0, countDays: all, shifts: crew(16, 37, 3),
};
