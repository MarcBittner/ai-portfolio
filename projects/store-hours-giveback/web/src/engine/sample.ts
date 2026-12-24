import type { Shift, Store } from "./types";
import { tidy } from "./plan";

const t = (h: number) => h * 2;
const days = (text: string) => [..."MTWTFSS"].map((_, i) => text[i] !== "-");
/** People on one shift line, one digit for each day from Monday to Sunday. */
type Line = [from: number, to: number, people: string];

const roster = (lines: Line[]): Shift[] =>
  tidy(lines.flatMap(([from, to, people]) => [...people].map((n, day) => ({ day, start: t(from), end: t(to), people: Number(n) }))));

const base = { minShift: 8, stockroom: 1, noticeDays: 0, readers: 2, countDays: days("MTWTFSS") };

/** Invented stores. Each one bends the same blueprint in a different place. */
export const SAMPLE: Store[] = [
  {
    ...base, name: "Canyon Flagship", format: "Street, two floors", access: t(6), lastOut: t(22), open: t(10), close: t(20), sunday: { open: t(10), close: t(19) },
    readers: 3, unitsOnHand: 21000, unitsSold: 520, deliveryUnits: 620, deliveryDays: days("M-W-F--"), deliveryAt: t(8), onlineOrders: 78, cutoff: t(16),
    visitors: 980, wage: 27, drift: 1.1, stockroom: 1.2, noticeDays: 14,
    shifts: roster([
      [6, 14.5, "3333334"],
      [9, 17.5, "3222343"],
      [11, 19.5, "2222330"],
      [12, 20.5, "2335660"],
      [11, 19.5, "0000006"],
      [12, 17, "0010033"],
      [16, 20, "3233240"],
      [15, 19, "0000001"],
      [10, 18.5, "1111000"],
      [13, 18, "1111110"],
    ]),
  },
  {
    ...base, name: "Harbor Street", format: "Street, stockroom off site", access: t(7), lastOut: t(21.5), open: t(10), close: t(20), sunday: { open: t(11), close: t(18) },
    readers: 1, unitsOnHand: 8200, unitsSold: 260, deliveryUnits: 380, deliveryDays: days("-T-T---"), deliveryAt: t(8), onlineOrders: 52, cutoff: t(15),
    visitors: 460, wage: 26, drift: 1.3, stockroom: 1.6,
    shifts: roster([
      [7, 15.5, "2121222"],
      [9, 17.5, "1313130"],
      [11, 19.5, "1101200"],
      [12, 20.5, "1131230"],
      [10, 18.5, "0000002"],
      [12, 17, "1000003"],
      [16, 20, "2213130"],
      [14, 18, "0000002"],
    ]),
  },
  {
    ...base, name: "Palm Court", format: "Mall", access: t(7), lastOut: t(22), open: t(10), close: t(21), sunday: { open: t(11), close: t(19) },
    unitsOnHand: 9800, unitsSold: 300, deliveryUnits: 360, deliveryDays: days("M--T---"), deliveryAt: t(8), onlineOrders: 34, cutoff: t(16),
    visitors: 560, wage: 22, drift: 0.9,
    shifts: roster([
      [7, 15.5, "2122220"],
      [9, 17.5, "1311123"],
      [11, 19.5, "1001230"],
      [13, 21.5, "1111120"],
      [11, 19.5, "0000003"],
      [12, 17, "1022202"],
      [17, 21, "2333320"],
      [15, 19, "0000002"],
      [10, 15, "1111110"],
    ]),
  },
  {
    ...base, name: "Riverwalk", format: "Mall", access: t(7), lastOut: t(22), open: t(10), close: t(21), sunday: { open: t(11), close: t(18) },
    unitsOnHand: 7600, unitsSold: 210, deliveryUnits: 300, deliveryDays: days("-T--F--"), deliveryAt: t(9), onlineOrders: 26, cutoff: t(17),
    visitors: 400, wage: 21, drift: 0.8,
    shifts: roster([
      [7, 15.5, "1121110"],
      [9, 17.5, "2213332"],
      [13, 21.5, "1111120"],
      [10, 18.5, "0000002"],
      [12, 17, "0010001"],
      [17, 21, "2323330"],
      [14, 18, "0000003"],
      [11, 17, "1110110"],
    ]),
  },
  {
    ...base, name: "Mission Lane", format: "Street, small", access: t(8), lastOut: t(20.5), open: t(10), close: t(19), sunday: { open: t(11), close: t(18) },
    readers: 1, unitsOnHand: 5400, unitsSold: 130, deliveryUnits: 190, deliveryDays: days("--W----"), deliveryAt: t(10), onlineOrders: 22, cutoff: t(15),
    visitors: 240, wage: 24, drift: 1, noticeDays: 14,
    shifts: roster([
      [8, 16.5, "1111111"],
      [9, 17.5, "2223330"],
      [11, 19.5, "1111110"],
      [10, 18.5, "0000002"],
      [12, 17, "0000001"],
      [15, 19, "2222220"],
      [14, 18, "0000001"],
    ]),
  },
  {
    ...base, name: "Lakeside Outlet", format: "Outlet", access: t(6), lastOut: t(22), open: t(10), close: t(21), sunday: { open: t(10), close: t(19) },
    unitsOnHand: 14500, unitsSold: 480, deliveryUnits: 700, deliveryDays: days("M-W----"), deliveryAt: t(7), onlineOrders: 12, cutoff: t(17),
    visitors: 760, wage: 20, drift: 0.7,
    shifts: roster([
      [6, 14.5, "2222222"],
      [9, 17.5, "3132333"],
      [11, 19.5, "1301120"],
      [13, 21.5, "1134550"],
      [11, 19.5, "0000005"],
      [12, 17, "0000002"],
      [17, 21, "3331220"],
      [15, 19, "0000001"],
      [12, 18, "1010010"],
    ]),
  },
  {
    ...base, name: "Covent Yard", format: "London, street", access: t(7), lastOut: t(21.5), open: t(10), close: t(20), sunday: { open: t(12), close: t(18) },
    unitsOnHand: 8800, unitsSold: 280, deliveryUnits: 420, deliveryDays: days("-T--F--"), deliveryAt: t(7), onlineOrders: 40, cutoff: t(14),
    visitors: 520, wage: 23, drift: 1.1, stockroom: 1.3,
    shifts: roster([
      [7, 15.5, "1211220"],
      [9, 17.5, "3233221"],
      [12, 20.5, "1222450"],
      [10, 18.5, "0000003"],
      [12, 17, "0000003"],
      [16, 20, "3233220"],
      [14, 18, "0000003"],
    ]),
  },
  {
    ...base, name: "Linden Arcade", format: "Munich, closed Sunday", access: t(8), lastOut: t(21), open: t(10), close: t(20), sunday: null,
    unitsOnHand: 7200, unitsSold: 230, deliveryUnits: 320, deliveryDays: days("M--T---"), deliveryAt: t(8), onlineOrders: 30, cutoff: t(16),
    visitors: 430, wage: 25, drift: 1, countDays: days("MTWTFS-"),
    shifts: roster([
      [8, 16.5, "2222220"],
      [9, 17.5, "1111120"],
      [12, 20.5, "2222330"],
      [16, 20, "2222230"],
      [10, 15, "1110110"],
    ]),
  },
];

/** The same rosters under peak trade. Labor is not raised, which is the point of looking. */
export const PEAK_LOAD = { visitors: 1.1, unitsSold: 1.25, deliveryUnits: 1.25, onlineOrders: 1.5 };

export const peakWeek = (stores: Store[]): Store[] =>
  stores.map((s) => ({
    ...s,
    visitors: Math.round(s.visitors * PEAK_LOAD.visitors),
    unitsSold: Math.round(s.unitsSold * PEAK_LOAD.unitsSold),
    deliveryUnits: Math.round(s.deliveryUnits * PEAK_LOAD.deliveryUnits),
    onlineOrders: Math.round(s.onlineOrders * PEAK_LOAD.onlineOrders),
  }));
