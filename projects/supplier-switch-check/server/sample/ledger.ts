import { addDays, dayNumber } from "../importers/fields.js";
import type { Entry } from "../importers/types.js";

export type AccountKey = "checking" | "savings" | "card";

/** What truly happened. Both supplier files are written from this one ledger. */
export interface Event {
  account: AccountKey; date: string; out: boolean; cents: number; text: string;
  type: "DIRECTDEPOSIT" | "POSDEBIT" | "POSCREDIT" | "ATMWITHDRAWAL" | "FEE" | "BILLPAYMENT" | "TRANSFER" | "DEPOSIT" | "PAYMENT";
  /** The new supplier still lists the pending record, this many days earlier and under another id. */
  pendingDaysBefore?: number;
  /** The new supplier posts it on another day. */
  newDate?: string;
  /** Only the current supplier has it: the bank reported it once and took it back. */
  shadow?: boolean;
}

export interface Ledger {
  person: string;
  accounts: { key: AccountKey; last4: string; closing: number }[];
  events: Event[];
  newFile: { without: AccountKey[]; historyDays?: number; minusIsOut: Record<AccountKey, boolean> };
}

export const NEW_FILE_AS_IN_THE_EXAMPLE = { checking: true, savings: true, card: false };

/** The same ledger with a new supplier that makes no mistake. */
export const withoutFaults = (l: Ledger): Ledger => ({
  ...l, newFile: { without: [], minusIsOut: NEW_FILE_AS_IN_THE_EXAMPLE },
  events: l.events.map(({ pendingDaysBefore: _pending, newDate: _date, ...e }) => e),
});

const money = (cents: number): number => Number(`${cents < 0 ? "-" : ""}${Math.floor(Math.abs(cents) / 100)}.${String(Math.abs(cents) % 100).padStart(2, "0")}`);
const NAMES = { checking: "Everyday Checking", savings: "Savings", card: "Credit Card" };
const customer = (person: string) => 7_000_000 + Number(person.replace(/\D/g, ""));
const inOrder = (events: Event[]) => events.toSorted((a, b) => a.date.localeCompare(b.date));

export function toCurrent(l: Ledger, fetched: string): Entry {
  const customerId = String(customer(l.person));
  const accountId = (k: AccountKey) => String(customer(l.person) * 10 + ["checking", "savings", "card"].indexOf(k));
  const transactions: unknown[] = [];
  let id = 100;
  for (const e of inOrder(l.events)) {
    const seconds = dayNumber(e.date) * 86_400;
    const row = (status: string, postedDate: number) => ({
      id: id++, amount: money(e.out ? -e.cents : e.cents), accountId: accountId(e.account), customerId, status, description: e.text,
      postedDate, transactionDate: postedDate, createdDate: postedDate + 90_000,
    });
    if (e.pendingDaysBefore !== undefined) transactions.push(row("shadow", seconds - e.pendingDaysBefore * 86_400));
    transactions.push(row(e.shadow ? "shadow" : "active", seconds));
  }
  return {
    person: l.person, format: "mastercard-open-finance-us", fetched_at: fetched,
    payload: {
      accounts: l.accounts.map((a) => ({
        id: accountId(a.key), customerId, name: NAMES[a.key], type: { checking: "checking", savings: "savings", card: "creditCard" }[a.key],
        accountNumberDisplay: a.last4, balance: money(a.closing), currency: "USD", balanceDate: dayNumber(fetched) * 86_400,
      })),
      transactions,
    },
  };
}

export function toNew(l: Ledger, fetched: string): Entry {
  const accountId = (k: AccountKey) => `${l.person.toLowerCase()}-${k}`;
  const first = l.newFile.historyDays ? addDays(fetched, -l.newFile.historyDays) : "0000";
  const transactions: unknown[] = [];
  let n = 1;
  for (const e of inOrder(l.events)) {
    const date = e.newDate ?? e.date;
    if (e.shadow || date < first || l.newFile.without.includes(e.account)) continue;
    const wrapper = e.account === "card" ? "locTransaction" : "depositTransaction";
    const row = (status: string, day: string) => ({ [wrapper]: {
      accountId: accountId(e.account), transactionId: `${l.person}-${String(n++).padStart(5, "0")}`, status, transactionType: e.type,
      // Half of the banks write midnight UTC, the others their own evening. Both name the same calendar day.
      postedTimestamp: customer(l.person) % 2 ? `${day}T00:00:00Z` : `${day}T21:30:00-05:00`,
      description: e.text, amount: money(e.out === l.newFile.minusIsOut[e.account] ? -e.cents : e.cents),
    } });
    if (e.pendingDaysBefore !== undefined) transactions.push(row("PENDING", addDays(date, -e.pendingDaysBefore)));
    transactions.push(row("POSTED", date));
  }
  return {
    person: l.person, format: "fdx", fetched_at: fetched,
    payload: {
      accounts: l.accounts.filter((a) => !l.newFile.without.includes(a.key)).map((a) => ({ [a.key === "card" ? "locAccount" : "depositAccount"]: {
        accountId: accountId(a.key), nickname: NAMES[a.key], accountType: { checking: "CHECKING", savings: "SAVINGS", card: "CREDITCARD" }[a.key],
        balanceType: a.key === "card" ? "LIABILITY" : "ASSET", accountNumberDisplay: `...${a.last4}`, currentBalance: money(a.closing),
      } })),
      transactions,
    },
  };
}
