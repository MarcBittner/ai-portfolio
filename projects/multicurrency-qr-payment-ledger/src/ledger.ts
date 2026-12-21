export type Currency = "USD" | "THB" | "BRL" | "VND";
export interface Line { account: string; currency: Currency; amount: number }
export interface Txn { id: number; key: string; memo: string; lines: Line[] }

export class LedgerError extends Error {}

export class Ledger {
  private txns: Txn[] = [];
  private byKey = new Map<string, Txn>();

  post(key: string, memo: string, lines: Line[]): { txn: Txn; replayed: boolean } {
    const prior = this.byKey.get(key);
    if (prior) {
      if (JSON.stringify(prior.lines) !== JSON.stringify(lines)) {
        throw new LedgerError(`idempotency key ${key} reused with a different body`);
      }
      return { txn: prior, replayed: true };
    }
    if (lines.length < 2) throw new LedgerError("a transaction needs at least two lines");
    const sums = new Map<Currency, number>();
    for (const l of lines) {
      if (!Number.isInteger(l.amount)) throw new LedgerError("amounts are integer minor units");
      sums.set(l.currency, (sums.get(l.currency) ?? 0) + l.amount);
    }
    for (const [cur, s] of sums) {
      if (s !== 0) throw new LedgerError(`unbalanced in ${cur}: off by ${s}`);
    }
    const txn: Txn = { id: this.txns.length + 1, key, memo, lines: lines.map((l) => ({ ...l })) };
    this.txns.push(txn);
    this.byKey.set(key, txn);
    return { txn, replayed: false };
  }

  all(): Txn[] {
    return this.txns;
  }

  balances(): Record<string, number> {
    const b: Record<string, number> = {};
    for (const t of this.txns) for (const l of t.lines) b[`${l.account}:${l.currency}`] = (b[`${l.account}:${l.currency}`] ?? 0) + l.amount;
    return b;
  }

  trialBalance(): Record<string, number> {
    const t: Record<string, number> = {};
    for (const x of this.txns) for (const l of x.lines) t[l.currency] = (t[l.currency] ?? 0) + l.amount;
    return t;
  }
}
