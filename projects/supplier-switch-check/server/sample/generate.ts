import { readFileSync } from "node:fs";
import { addDays, dayNumber } from "../importers/fields.js";
import type { Entry } from "../importers/types.js";
import { everyDays, HAND_WRITTEN, monthly } from "./hand.js";
import { NEW_FILE_AS_IN_THE_EXAMPLE, toCurrent, toNew, withoutFaults, type AccountKey, type Event, type Ledger } from "./ledger.js";

export interface Rates {
  seed: number; people: number; fetched_on: string; first_day: string; short_history_days: number;
  chance_per_person: Record<string, number>; chance_per_person_in_the_new_file: Record<string, number>;
  chance_per_purchase_in_the_new_file: Record<string, number>;
}
export const readRates = (file: URL | string): Rates => JSON.parse(readFileSync(file, "utf8")) as Rates;

function random(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4_294_967_296;
  };
}

const HOLIDAYS = new Set(["2025-11-27", "2025-12-25", "2026-01-01", "2026-05-25", "2026-07-03", "2026-09-07", "2026-11-26"]);
function workday(date: string): string {
  while (HOLIDAYS.has(date) || [0, 6].includes(new Date(`${date}T00:00:00Z`).getUTCDay())) date = addDays(date, -1);
  return date;
}

function onePerson(person: string, rates: Rates): Ledger {
  const next = random(rates.seed * 31 + Number(person.slice(2)));
  const [last, first] = [addDays(rates.fetched_on, -1), rates.first_day];
  const int = (low: number, high: number) => low + Math.floor(next() * (high - low + 1));
  const pick = <T>(xs: readonly T[]): T => xs[int(0, xs.length - 1)]!;
  const chance = (p: number | undefined) => next() < (p ?? 0);
  const own = (name: string) => chance(rates.chance_per_person[name]);
  const ofNew = (name: string) => chance(rates.chance_per_person_in_the_new_file[name]);
  const day = () => addDays(first, int(0, dayNumber(last) - dayNumber(first)));
  const events: Event[] = [];
  const add = (account: AccountKey, date: string, out: boolean, cents: number, text: string, type: Event["type"], more: Partial<Event> = {}) => {
    if (date >= first && date <= last) events.push({ account, date, out, cents, text, type, ...more });
  };

  const monthlyIncome = next() < 0.55 ? int(300_000, 400_000) : int(180_000, 700_000);
  if (own("irregular_pay")) {
    for (let d = addDays(first, int(0, 12)); d <= last; d = addDays(d, int(3, 34))) add("checking", d, false, int(20, 100) * monthlyIncome / 100 | 0, "GIG PAYOUT", "DIRECTDEPOSIT");
  } else {
    const [dates, perYear] = pick([
      [everyDays("2025-11-21", 7, last), 52], [everyDays(pick(["2025-11-21", "2025-11-28"]), 14, last), 26],
      [everyDays(pick(["2025-11-21", "2025-11-28"]), 14, last), 26], [[...monthly(15), ...monthly(31)], 24], [monthly(pick([1, 25, 31])), 12],
    ] as [string[], number][]);
    const amount = Math.round((monthlyIncome * 12) / perYear);
    for (const d of dates) add("checking", workday(d), false, amount, "EMPLOYER PAYROLL", "DIRECTDEPOSIT");
  }
  const paid = events.filter((e) => e.date > addDays(rates.fetched_on, -360));
  if (ofNew("pending_pay_returns_under_new_id") && paid.length) pick(paid).pendingDaysBefore = int(1, 3);

  const purchase = (account: AccountKey, date: string, cents: number, text: string) => {
    const at = rates.chance_per_purchase_in_the_new_file;
    const later = chance(at.posted_a_day_later) && date < last;
    add(account, date, true, cents, text, "POSDEBIT", {
      ...(later ? { newDate: addDays(date, 1) } : {}), ...(chance(at.pending_returns_under_new_id) ? { pendingDaysBefore: int(1, 2) } : {}),
    });
  };
  const rent = Math.round((monthlyIncome * int(25, 38)) / 100);
  for (const d of monthly(pick([1, 3, 5]))) add("checking", d, true, rent, "RENT", "BILLPAYMENT");
  const phone = int(3500, 9900);
  for (const d of monthly(int(6, 27))) add("checking", d, true, phone, "PHONE BILL", "BILLPAYMENT");
  for (const d of monthly(int(6, 27))) add("checking", d, true, int(2, 10) * 2000, "ATM CASH", "ATMWITHDRAWAL");
  for (let i = 0; i < 52; i++) purchase("checking", day(), int(900, monthlyIncome / 25 | 0), pick(["GROCERY MARKET", "GAS STATION", "PHARMACY", "BOOK SHOP", "BAKERY"]));
  if (own("two_equal_purchases_on_one_day")) {
    const [d, cents] = [day(), int(300, 900)];
    for (let i = 0; i < 2; i++) add("checking", d, true, cents, "COFFEE BAR", "POSDEBIT");
  }
  if (own("refund")) {
    const back = pick(events.filter((e) => e.type === "POSDEBIT"));
    add("checking", addDays(back.date, int(2, 9)), false, back.cents, `REFUND ${back.text}`, "POSCREDIT");
  }
  if (own("shadow_record")) add("checking", day(), next() < 0.7, int(1000, 40_000), "GAS STATION HOLD", "POSDEBIT", { shadow: true });

  const accounts: Ledger["accounts"] = [{ key: "checking", last4: String(int(1000, 4999)), closing: 0 }];
  const without: AccountKey[] = [];
  if (own("second_account")) {
    accounts.push({ key: "savings", last4: String(int(5000, 7999)), closing: int(150_000, 900_000) });
    const amount = int(2, 14) * 5000;
    const neutral = own("transfer_with_neutral_wording") ? `ONLINE BANKING ${int(1000, 9999)}` : null;
    const [from, to]: AccountKey[] = next() < 0.6 ? ["savings", "checking"] : ["checking", "savings"];
    for (const d of monthly(int(2, 28))) {
      add(from!, d, true, amount, neutral ?? `TRANSFER TO ${to!.toUpperCase()}`, "TRANSFER");
      add(to!, addDays(d, int(0, 2)), false, amount, neutral ?? `TRANSFER FROM ${from!.toUpperCase()}`, "TRANSFER");
    }
    if (own("second_pay_into_second_account")) {
      const side = int(300, 900) * 100;
      for (const d of monthly(20)) add("savings", workday(d), false, side, "SECOND JOB PAY", "DIRECTDEPOSIT");
    } else if (!own("second_account_without_evidence")) for (const d of monthly(12)) if (next() < 0.4) add("savings", d, true, int(1, 5) * 2000, "ATM CASH", "ATMWITHDRAWAL");
    if (ofNew("second_account_missing")) without.push("savings");
  }
  if (own("card_account")) {
    accounts.push({ key: "card", last4: String(int(8000, 9999)), closing: -int(5000, 90_000) });
    for (const due of monthly(26)) {
      let total = 0;
      for (let i = int(1, 3); i > 0; i--) {
        const cents = int(1500, 16_000);
        total += cents;
        purchase("card", addDays(due, -int(3, 22)), cents, pick(["ONLINE SHOP", "SHOE STORE", "RESTAURANT", "TRAIN TICKET"]));
      }
      add("checking", due, true, total, "CARD PAYMENT", "BILLPAYMENT");
      add("card", addDays(due, 1), false, total, "CARD PAYMENT THANK YOU", "PAYMENT");
    }
  }

  const tight = own("days_below_zero");
  if (tight) for (let i = int(0, 3); i > 0; i--) add("checking", addDays(last, -int(5, 85)), true, 3500, "OVERDRAFT FEE", "FEE");
  accounts[0]!.closing = closingFor(events, tight ? int(1, 11) : 0, int(2000, 180_000), last);
  return {
    person, accounts, events,
    newFile: {
      without, ...(ofNew("short_history") ? { historyDays: rates.short_history_days } : {}),
      minusIsOut: {
        ...NEW_FILE_AS_IN_THE_EXAMPLE, card: ofNew("card_where_minus_is_money_out"),
        ...(ofNew("deposit_account_where_plus_is_money_out") ? { checking: false, savings: false } : {}),
      },
    },
  };
}

/** The closing balance that puts about `days` of the last 90 days below zero, or none with `spare` cents left on the lowest day. */
function closingFor(events: Event[], days: number, spare: number, last: string): number {
  const net = new Map<string, number>();
  for (const e of events) if (e.account === "checking" && !e.shadow) net.set(e.date, (net.get(e.date) ?? 0) + (e.out ? -e.cents : e.cents));
  const levels: number[] = [];
  let level = 0;
  for (let i = 0; i < 90; i++) {
    levels.push(level);
    level -= net.get(addDays(last, -i)) ?? 0;
  }
  levels.sort((a, b) => a - b);
  return days ? -levels[days]! : -levels[0]! + spare;
}

export interface SamplePair { person: string; current: Entry; next: Entry }

export function* samplePeople(rates: Rates, { only = "all", faultless = false } = {}): Generator<SamplePair> {
  const written = new Map(HAND_WRITTEN.map((l) => [l.person, l]));
  const total = only === "hand" ? 0 : rates.people + written.size;
  const names = only === "hand" ? [...written.keys()] : Array.from({ length: total }, (_, i) => `P-${String(i + 1).padStart(3, "0")}`);
  for (const person of names) {
    const truth = written.get(person) ?? onePerson(person, rates);
    const l = faultless ? withoutFaults(truth) : truth;
    yield { person, current: toCurrent(l, rates.fetched_on), next: toNew(l, rates.fetched_on) };
  }
}
