import { addDays } from "../importers/fields.js";
import { NEW_FILE_AS_IN_THE_EXAMPLE, type AccountKey, type Event, type Ledger } from "./ledger.js";

const FIRST = "2025-11-15";
const LAST = "2026-12-14";

export function everyDays(from: string, step: number, last = LAST): string[] {
  const days: string[] = [];
  for (let d = from; d <= last; d = addDays(d, step)) days.push(d);
  return days;
}
/** One date per month; day 31 means the last day of the month. */
export function monthly(day: number, first = FIRST, last = LAST): string[] {
  const days: string[] = [];
  for (let m = 0; m < 14; m++) {
    const [year, month] = [2025 + Math.floor((10 + m) / 12), (10 + m) % 12];
    const length = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
    days.push(new Date(Date.UTC(year, month, Math.min(day, length))).toISOString().slice(0, 10));
  }
  return days.filter((d) => d >= first && d <= last);
}

const pay = (dates: string[], cents: number, text = "EMPLOYER PAYROLL"): Event[] =>
  dates.map((date) => ({ account: "checking", date, out: false, cents, text, type: "DIRECTDEPOSIT" }));
const spend = (dates: string[], cents: number, text: string, type: Event["type"] = "POSDEBIT", account: AccountKey = "checking"): Event[] =>
  dates.map((date) => ({ account, date, out: true, cents, text, type }));
const move = (dates: string[], cents: number, from: AccountKey, to: AccountKey, out: string, into: string): Event[] =>
  dates.flatMap((date) => [
    { account: from, date, out: true, cents, text: out, type: "TRANSFER" as const },
    { account: to, date, out: false, cents, text: into, type: "TRANSFER" as const },
  ]);
const living = (rent: number): Event[] => [
  ...spend(monthly(1), rent, "RENT", "BILLPAYMENT"), ...spend(monthly(9), 21_840, "GROCERY MARKET"),
  ...spend(monthly(22), 17_425, "GROCERY MARKET"), ...spend(monthly(17), 6000, "ATM CASH", "ATMWITHDRAWAL"),
];
const FRIDAYS = everyDays("2025-12-05", 14);
const complete = { without: [], minusIsOut: NEW_FILE_AS_IN_THE_EXAMPLE };

/** Six people whose numbers can be worked out on paper. */
export const HAND_WRITTEN: Ledger[] = [
  {
    person: "P-014",
    accounts: [{ key: "checking", last4: "4014", closing: 1_182_300 }, { key: "savings", last4: "8014", closing: 660_000 }],
    events: [...pay(FRIDAYS, 148_000), ...living(120_000),
      ...move(monthly(3), 60_000, "savings", "checking", "TRANSFER TO CHECKING", "TRANSFER FROM SAVINGS")],
    newFile: { ...complete, without: ["savings"] },
  },
  {
    person: "P-031",
    accounts: [{ key: "checking", last4: "4031", closing: 920_000 }],
    events: [...pay([...monthly(15), ...monthly(31)], 170_000).map((e) => (e.date === "2026-08-31" ? { ...e, pendingDaysBefore: 3 } : e)), ...living(130_000)],
    newFile: complete,
  },
  {
    person: "P-077",
    accounts: [{ key: "checking", last4: "4077", closing: 698_000 }, { key: "card", last4: "9077", closing: -18_525 }],
    events: [...pay(FRIDAYS, 152_000), ...living(125_000),
      ...spend(monthly(8), 14_025, "HARDWARE STORE", "POSDEBIT", "card"), ...spend(monthly(19), 18_525, "FURNITURE STORE", "POSDEBIT", "card"),
      ...move(monthly(27), 32_550, "checking", "card", "CARD PAYMENT", "CARD PAYMENT THANK YOU")],
    newFile: { without: [], minusIsOut: { ...NEW_FILE_AS_IN_THE_EXAMPLE, card: true } },
  },
  {
    person: "P-090",
    accounts: [{ key: "checking", last4: "4090", closing: 1_010_000 }],
    events: [...pay(FRIDAYS, 180_000), ...living(140_000), ...spend(["2026-06-18"], 4310, "PHARMACY")],
    newFile: { ...complete, historyDays: 180 },
  },
  {
    person: "P-052",
    accounts: [{ key: "checking", last4: "4052", closing: 880_000 }],
    events: [...pay(FRIDAYS, 148_000), ...pay(["2025-12-10"], 600_000, "YEAR END BONUS"), ...living(120_000)],
    newFile: complete,
  },
  {
    person: "P-108",
    accounts: [{ key: "checking", last4: "4108", closing: 630_000 }, { key: "savings", last4: "8108", closing: 910_000 }],
    events: [...pay([...monthly(1), ...monthly(15)], 80_000),
      ...spend(monthly(1), 80_000, "RENT", "BILLPAYMENT", "savings"), ...spend(monthly(11), 4000, "ATM CASH", "ATMWITHDRAWAL", "savings"),
      ...spend(monthly(9), 21_840, "GROCERY MARKET"), ...spend(monthly(17), 6000, "ATM CASH", "ATMWITHDRAWAL"),
      ...["GIFT FROM AUNT", "GIFT FROM UNCLE"].map((text): Event => ({ account: "checking", date: "2026-05-20", out: false, cents: 50_000, text, type: "DEPOSIT" }))],
    newFile: complete,
  },
];
