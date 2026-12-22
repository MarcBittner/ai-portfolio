export type Account = "receivable" | "settlement" | "fee_income";
export interface Entry { ref: string; lines: { account: Account; cents: number }[] }

/** Double entry: debits positive, credits negative, every entry sums to zero, a ref posts once. */
export class Ledger {
  readonly entries: Entry[] = [];

  post(entry: Entry): void {
    if (entry.lines.reduce((a, l) => a + l.cents, 0) !== 0) throw new Error("unbalanced entry");
    if (this.entries.some((e) => e.ref === entry.ref)) throw new Error(`already posted: ${entry.ref}`);
    this.entries.push(entry);
  }

  balance(account: Account): number {
    return this.entries.flatMap((e) => e.lines).filter((l) => l.account === account).reduce((a, l) => a + l.cents, 0);
  }
}
