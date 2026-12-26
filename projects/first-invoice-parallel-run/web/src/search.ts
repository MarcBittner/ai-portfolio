import { type Contract, daysIn, KEYS, type Key, type Line, meter, meterChanged, OPTIONS, price, priceUnits, type Rules, type UsageEvent } from "./engine";
import type { Book } from "./files";

export interface Fix { discount?: number; start?: string; rules?: Partial<Rules> }
export type Choice = { kind: "fix"; fix: Fix } | { kind: "ours"; difference: number } | { kind: "hold" };
export type Choices = Record<string, Choice>;
export interface Compared { account: string; month: string; old: number; ours: number; line?: Line; contract: Contract; rules: Rules } // contract and rules as priced, with any fix
export interface Evidence {
  key: Key;
  value: string;
  tied: string[]; // every value that explains as many invoices as the best
  undecided: boolean;
  next?: { value: string; loses: number; accounts: string[] };
  costs: number; // invoices lost because the reader set this value
}
export interface Found { rules: Rules; matched: number; total: number; tried: number; evidence: Evidence[]; pins: Partial<Rules> }
export interface Candidate { fix?: Fix; kind: "contract" | "rule" | "event"; event?: UsageEvent; twice?: boolean; others: number; until?: string }

export const STANDARD_COUNT = KEYS.reduce((n, k) => n * OPTIONS[k].length, 1);

const METER: Key[] = ["zone", "clock", "copies", "round"];
const PRICE: Key[] = ["tiers", "fee", "discount", "minimum"];

function combinations(keys: Key[]): Partial<Rules>[] {
  return keys.reduce<Partial<Rules>[]>((sets, key) => sets.flatMap((s) => OPTIONS[key].map((v) => ({ ...s, [key]: v }))), [{}]);
}

const amended = (c: Contract, fix?: Fix): Contract => ({ ...c, discount: fix?.discount ?? c.discount, start: fix?.start ?? c.start });
const chosenFix = (choices: Choices, account: string) => {
  const choice = choices[account];
  return choice?.kind === "fix" ? choice.fix : undefined;
};

export function compare(book: Book, rules: Rules, choices: Choices): Compared[] {
  return book.invoices.map(({ account, month, total }) => {
    const fix = chosenFix(choices, account);
    const contract = amended(book.contracts.get(account)!, fix), used = { ...rules, ...fix?.rules };
    const line = price(contract, book.events.get(account) ?? [], month, used);
    return { account, month, old: total, ours: line?.total ?? 0, line, contract, rules: used };
  });
}

/** The decisions that still apply: the rules alone do not explain the account, and a chosen change still makes it match. */
export function current(book: Book, rules: Rules, choices: Choices): Choices {
  const differ = (c: Choices) => new Set(compare(book, rules, c).filter((r) => r.old !== r.ours).map((r) => r.account));
  const alone = differ({}), decided = differ(choices);
  return Object.fromEntries(Object.entries(choices).filter(([a, choice]) => alone.has(a) && (choice.kind !== "fix" || !decided.has(a))));
}

/** Tries every combination of the eight rules against every old invoice and keeps the one that explains most. */
export function findRules(book: Book, from: Rules, pins: Partial<Rules>): Found {
  const meters = combinations(METER), prices = combinations(PRICE);
  const hits: Uint8Array[] = book.invoices.map(() => new Uint8Array(meters.length * prices.length));
  const metered = new Map<string, Map<string, number>[]>();
  book.invoices.forEach((invoice, row) => {
    let months = metered.get(invoice.account);
    if (!months) {
      const events = book.events.get(invoice.account) ?? [];
      months = meters.map((m) => meter(events, m as Rules));
      metered.set(invoice.account, months);
    }
    const contract = book.contracts.get(invoice.account)!;
    const byUnits = new Map<number, boolean[]>();
    months.forEach((month, m) => {
      const units = month.get(invoice.month) ?? 0;
      let match = byUnits.get(units);
      if (!match) {
        match = prices.map((p) => priceUnits(contract, units, invoice.month, p as Rules)?.total === invoice.total);
        byUnits.set(units, match);
      }
      match.forEach((yes, p) => { if (yes) hits[row][m * prices.length + p] = 1; });
    });
  });

  const sets = meters.flatMap((m) => prices.map((p) => ({ ...m, ...p }) as Rules));
  const scores = sets.map((_, s) => hits.reduce((n, row) => n + row[s], 0));
  // On a tie, keep the set with the fewest changes from the rules we started with.
  const closeness = sets.map((s) => KEYS.filter((k) => s[k] === from[k]).length);
  const best = (allowed: (r: Rules) => boolean) => {
    let top = -1;
    sets.forEach((set, s) => {
      if (allowed(set) && (top < 0 || scores[s] > scores[top] || (scores[s] === scores[top] && closeness[s] > closeness[top]))) top = s;
    });
    return top;
  };
  const pinned = (r: Rules, except?: Key) => KEYS.every((k) => k === except || !pins[k] || r[k] === pins[k]);

  const top = best((r) => pinned(r));
  const evidence = KEYS.map((key): Evidence => {
    const rivals = OPTIONS[key].map((value) => ({ value: value as string, s: best((r) => pinned(r, key) && r[key] === value) }));
    const value = sets[top][key];
    const free = Math.max(...rivals.map((r) => scores[r.s]));
    const tied = rivals.filter((r) => scores[r.s] === scores[top]).map((r) => r.value);
    const next = rivals.filter((r) => r.value !== value).sort((a, b) => scores[b.s] - scores[a.s])[0];
    return {
      key, value, tied,
      undecided: !pins[key] && tied.length > 1,
      costs: pins[key] ? free - scores[top] : 0,
      next: {
        value: next.value,
        loses: scores[top] - scores[next.s],
        accounts: [...new Set(book.invoices.filter((_, row) => hits[row][top] && !hits[row][next.s]).map((i) => i.account))],
      },
    };
  });
  return { rules: sets[top], matched: scores[top], total: book.invoices.length, tried: sets.length, evidence, pins };
}

/** Every single change that makes all of one account's invoices match, given the shared rules. */
export function diagnose(book: Book, rules: Rules, account: string): Candidate[] {
  const contract = book.contracts.get(account)!;
  const events = book.events.get(account) ?? [];
  const invoices = book.invoices.filter((i) => i.account === account);
  const usual = meter(events, rules);
  const fits = (c: Contract, r: Rules, months: Map<string, number>) =>
    invoices.every((i) => priceUnits(c, months.get(i.month) ?? 0, i.month, r)?.total === i.total);
  if (fits(contract, rules, usual)) return [];
  const found: Candidate[] = [];

  for (const key of KEYS)
    for (const value of OPTIONS[key]) {
      const other = { ...rules, [key]: value };
      if (value !== rules[key] && fits(contract, other, meter(events, other)))
        found.push({ kind: "rule", fix: { rules: { [key]: value } }, others: 0 });
    }

  for (let discount = 0; discount <= 6000; discount += 100)
    if (discount !== contract.discount && fits({ ...contract, discount }, rules, usual)) found.push({ kind: "contract", fix: { discount }, others: 0 });

  const starts = [...new Set(invoices.map((i) => i.month))]
    .flatMap((m) => Array.from({ length: daysIn(m) }, (_, d) => `${m}-${String(d + 1).padStart(2, "0")}`))
    .filter((start) => start !== contract.start && fits({ ...contract, start }, rules, usual));
  if (starts.length) found.push({ kind: "contract", fix: { start: starts[0] }, others: starts.length - 1, until: starts.at(-1) });

  const changed = meterChanged(events, rules);
  for (const twice of [false, true]) {
    const hits = events.filter((e) => fits(contract, rules, changed(e, twice)));
    if (hits.length) found.push({ kind: "event", event: hits[0], twice, others: hits.length - 1 });
  }
  return found;
}

export const decide = (choices: Choices, account: string, choice: Choice): Choices => ({ ...choices, [account]: choice });

export interface Status { account: string; state: "match" | "open" | "ours" | "fixed" | "held"; difference: number }

export function goLive(book: Book, found: Found, choices: Choices) {
  const byAccount = new Map<string, Compared[]>();
  for (const row of compare(book, found.rules, choices)) byAccount.set(row.account, [...(byAccount.get(row.account) ?? []), row]);
  const accounts = [...byAccount].map(([account, rows]): Status => {
    const choice = choices[account];
    const difference = rows.reduce((n, r) => n + r.ours - r.old, 0);
    const match = rows.every((r) => r.ours === r.old);
    if (choice?.kind === "hold") return { account, state: "held", difference };
    if (match) return { account, state: choice?.kind === "fix" ? "fixed" : "match", difference };
    // An accepted difference is accepted at that amount only; other rules give another amount and it opens again.
    return { account, state: choice?.kind === "ours" && choice.difference === difference ? "ours" : "open", difference };
  });
  const open = accounts.filter((a) => a.state === "open");
  const undecided = found.evidence.filter((e) => e.undecided).map((e) => e.key);
  const weak = found.matched * 2 < found.total;
  const held = accounts.filter((a) => a.state === "held").length;
  return { accounts, open, undecided, weak, held, going: accounts.length - held - open.length, ready: !open.length && !undecided.length && !weak && held < accounts.length };
}

/** What "days in the month" and "days out of 30" would differ by if the newest month had 31 days. */
export function longMonthEffect(book: Book): { cents: number; invoices: number } {
  const month = book.invoices.map((i) => i.month).sort().at(-1)!;
  let cents = 0, invoices = 0;
  for (const i of book.invoices.filter((x) => x.month === month)) {
    const contract = book.contracts.get(i.account)!;
    const fee = (basis: Rules["fee"]) =>
      priceUnits(contract, 0, month, { zone: "UTC", clock: "used", copies: "once", round: "none", tiers: "volume", discount: "usage", minimum: "after", fee: basis }, 31)!.fee;
    const gap = Math.abs(fee("actual") - fee("thirty"));
    cents += gap;
    if (gap) invoices++;
  }
  return { cents, invoices };
}
