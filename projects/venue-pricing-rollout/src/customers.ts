import type { Settings, Customer } from "./types.js";

// Invented booking exports, each in the shape its own system would produce.
export const NOW = "2027-01-04T08:00";
const DAYS = ["2027-01-05", "2027-01-06", "2027-01-08", "2027-01-09"];
const PAST_WEEKS = [1, 2, 3, 4];

const shift = (day: string, weeks: number) => new Date(Date.parse(day + "T00:00Z") - weeks * 7 * 864e5).toISOString().slice(0, 10);

function yogaRows(): Record<string, string>[] {
  const classes: [string, number, number[], number, number][] = [
    ["07:00", 14, [13, 14, 12, 14], 2400, 11],
    ["12:00", 14, [4, 5, 3, 4], 2000, 3],
    ["18:00", 14, [10, 9, 11, 9], 2400, 8],
  ];
  const rows: Record<string, string>[] = [];
  DAYS.forEach((day) => {
    for (const [time, spots, past, cents, now] of classes) {
      PAST_WEEKS.forEach((w) => rows.push({ class_id: `Y${shift(day, w)}-${time}`, starts_at: `${shift(day, w)}T${time}`, spots: String(spots), booked: String(past[w - 1]), cancelled: "0", drop_in_cents: String(cents), member_cents: String(cents - 800), kind: "public" }));
      const priv = day === "2027-01-06" && time === "18:00";
      rows.push({ class_id: `Y${day}-${time}`, starts_at: `${day}T${time}`, spots: String(spots), booked: String(priv ? 0 : now + 2), cancelled: priv ? "0" : "2", drop_in_cents: String(cents), member_cents: String(cents - 800), kind: priv ? "private_hold" : "public" });
    }
  });
  rows.push({ ...rows[rows.length - 1] });
  return rows;
}

function hallRows(): Record<string, string>[] {
  const blocks: [string, string[], number, string][] = [
    ["10:00", ["Open", "Open", "Confirmed", "Open"], 320, "Open"],
    ["18:00", ["Confirmed", "Confirmed", "Confirmed", "Open"], 480, "Open"],
  ];
  const rows: Record<string, string>[] = [];
  let n = 100;
  const row = (date: string, start: string, rate: number, state: string) => ({ Ref: `H-${n++}`, Start: `${date}T${start}`, ListRate: `${rate}.00`, DepositPaid: state === "Confirmed" ? "100.00" : "0.00", State: state });
  DAYS.forEach((day, i) => {
    for (const [time, past, rate, now] of blocks) {
      PAST_WEEKS.forEach((w) => rows.push(row(shift(day, w), time, rate, past[w - 1])));
      const state = i === 3 && time === "18:00" ? "Hold" : i === 1 && time === "18:00" ? "Confirmed" : now;
      rows.push(row(day, time, rate, state));
      if (i === 0 && time === "10:00") rows.push(row(day, "14:00", 320, "Cancelled"));
    }
  });
  return rows;
}

export const CUSTOMERS: Customer[] = [
  {
    id: "studio",
    name: "Juniper Yoga Studio",
    system: "class booking app",
    goLive: "2027-01-08",
    floor: 16,
    ceiling: 32,
    promo: { name: "New Year lunch offer", day: "2027-01-08", time: "12:00", price: 20 },
    priceColumns: ["drop_in_cents", "member_cents"],
    publicPriceColumn: "drop_in_cents",
    priceUnit: "cents",
    rows: yogaRows(),
  },
  {
    id: "hall",
    name: "Foundry Event Hall",
    system: "venue calendar",
    goLive: "2027-01-12",
    floor: 250,
    ceiling: 650,
    promo: { name: "Members' morning rate", day: "2027-01-06", time: "10:00", price: 320 },
    priceColumns: ["DepositPaid", "ListRate"],
    publicPriceColumn: "ListRate",
    priceUnit: "dollars",
    rows: hallRows(),
  },
];

export const DRAFT: Record<string, Settings> = {
  studio: { priceColumn: "drop_in_cents", priceUnit: "dollars", cancelled: "sold", holds: "price", promos: "ignore" },
  hall: { priceColumn: "DepositPaid", priceUnit: "cents", cancelled: "sold", holds: "price", promos: "ignore" },
};
