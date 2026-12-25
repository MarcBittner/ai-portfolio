import { Database } from 'bun:sqlite';
import { usd } from '../money';
import type { Entry, Invoice, Match, RevenueLine, State, Terms, Tie, Wire } from '../types';
import { BooksError } from './errors';
import { problem } from './matching';
import { earnedInMonth, earnedThrough, isDate, monthEnd, monthsBetween, prorate, type Line } from './schedule';

export { BooksError };

const SCHEMA = `
CREATE TABLE periods (month TEXT PRIMARY KEY, closed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE contract_lines (id INTEGER PRIMARY KEY, kind TEXT NOT NULL UNIQUE, label TEXT NOT NULL,
  cents INTEGER NOT NULL CHECK (cents > 0), start TEXT NOT NULL, end TEXT NOT NULL, seats INTEGER);
CREATE TABLE invoices (id TEXT PRIMARY KEY, contract_line INTEGER NOT NULL UNIQUE REFERENCES contract_lines(id),
  issued TEXT NOT NULL, cents INTEGER NOT NULL CHECK (cents > 0));
CREATE TABLE wires (ref TEXT PRIMARY KEY, date TEXT NOT NULL, payer TEXT NOT NULL, memo TEXT NOT NULL,
  cents INTEGER NOT NULL CHECK (cents > 0), posted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE applications (wire TEXT NOT NULL REFERENCES wires(ref), invoice TEXT NOT NULL REFERENCES invoices(id),
  cents INTEGER NOT NULL CHECK (cents > 0), PRIMARY KEY (wire, invoice));
CREATE TABLE entries (id INTEGER PRIMARY KEY, source TEXT NOT NULL UNIQUE, date TEXT NOT NULL, memo TEXT NOT NULL);
CREATE TABLE lines (entry INTEGER NOT NULL REFERENCES entries(id), account TEXT NOT NULL,
  debit INTEGER NOT NULL DEFAULT 0 CHECK (debit >= 0), credit INTEGER NOT NULL DEFAULT 0 CHECK (credit >= 0),
  contract_line INTEGER REFERENCES contract_lines(id), CHECK ((debit = 0) <> (credit = 0)));
CREATE TRIGGER entries_closed BEFORE INSERT ON entries
  WHEN NOT EXISTS (SELECT 1 FROM periods WHERE month = substr(NEW.date, 1, 7) AND closed = 0)
  BEGIN SELECT RAISE(ABORT, 'this month is closed'); END;
CREATE TRIGGER lines_closed BEFORE INSERT ON lines
  WHEN NOT EXISTS (SELECT 1 FROM entries e JOIN periods p ON p.month = substr(e.date, 1, 7) WHERE e.id = NEW.entry AND p.closed = 0)
  BEGIN SELECT RAISE(ABORT, 'this month is closed'); END;
${['entries', 'lines']
  .flatMap((t) =>
    ['UPDATE', 'DELETE'].map(
      (op) => `CREATE TRIGGER ${t}_no_${op} BEFORE ${op} ON ${t} BEGIN SELECT RAISE(ABORT, 'entries are reversed, not changed'); END;`
    )
  )
  .join('\n')}
`;

const CONTRACT = {
  customer: 'Juniper Robotics',
  start: '2026-01-01',
  end: '2026-12-31',
  seats: 10,
  seatPriceCents: 120_000
};
const SIGNED: Terms = { seats: 6, effective: '2026-09-16' };
const SIGNED_ON = '2026-10-14';
const WIRE = { ref: 'WIRE-7741', date: '2026-10-28', payer: 'JUNIPER ROBOTICS INC', memo: 'ONBOARDING AND EXTRA SEATS' };
const WIRE_FEE = 2_500;

const ACCOUNTS = ['Cash', 'Accounts receivable', 'Deferred revenue', 'Revenue', 'Bank fees'] as const;
type Account = (typeof ACCOUNTS)[number];
type Posting = { account: Account; debit?: number; credit?: number; line?: number };
type ContractLine = Line & { id: number; kind: string; label: string; seats: number | null };

const MONTHS = monthsBetween(CONTRACT.start.slice(0, 7), CONTRACT.end.slice(0, 7));
const monthName = (month: string) => new Date(`${month}-01T00:00:00Z`).toLocaleDateString('en-US', { month: 'long', timeZone: 'UTC' });
const sum = (ns: number[]) => ns.reduce((a, b) => a + b, 0);

export class Books {
  db!: Database;

  constructor() {
    this.reset();
  }

  reset(): void {
    this.db?.close();
    this.db = new Database(':memory:', { strict: true });
    this.db.run('PRAGMA foreign_keys = ON');
    this.db.run(SCHEMA);
    for (const m of MONTHS) this.db.run('INSERT INTO periods (month) VALUES (?)', [m]);
    this.bill('subscription', `${CONTRACT.seats} seats, full year`, CONTRACT.start, CONTRACT.start, CONTRACT.seats * CONTRACT.seatPriceCents);
    this.receiveWire({ ref: 'WIRE-5120', date: '2026-01-20', payer: WIRE.payer, memo: 'INV-1001', cents: 1_200_000 });
    this.postWire({ ref: 'WIRE-5120', applications: [{ invoice: 'INV-1001', cents: 1_200_000 }], feeCents: 0 });
    for (const m of MONTHS.filter((m) => m <= '2026-09')) {
      if (m === '2026-09') this.bill('onboarding', 'Onboarding, delivered 30 Sep', '2026-09-30', '2026-09-30', 185_000, '2026-09-30');
      this.closeMonth(m);
    }
  }

  private all<T>(sql: string, ...args: (string | number)[]): T[] {
    return this.db.query(sql).all(...args) as T[];
  }

  private one<T>(sql: string, ...args: (string | number)[]): T {
    return this.db.query(sql).get(...args) as T;
  }

  private entry(source: string, date: string, memo: string, postings: Posting[]): void {
    const rows = postings.filter((p) => p.debit || p.credit);
    const off = sum(rows.map((p) => (p.debit ?? 0) - (p.credit ?? 0)));
    if (off !== 0) throw new Error(`entry ${source} is off by ${off} cents`);
    if (!rows.length) return;
    const id = Number(this.db.run('INSERT INTO entries (source, date, memo) VALUES (?, ?, ?)', [source, date, memo]).lastInsertRowid);
    for (const p of rows) {
      this.db.run('INSERT INTO lines (entry, account, debit, credit, contract_line) VALUES (?, ?, ?, ?, ?)', [
        id, p.account, p.debit ?? 0, p.credit ?? 0, p.line ?? null
      ]);
    }
  }

  private bill(kind: string, label: string, issued: string, start: string, cents: number, end = CONTRACT.end, seats: number | null = null): void {
    const line = Number(
      this.db.run('INSERT INTO contract_lines (kind, label, cents, start, end, seats) VALUES (?, ?, ?, ?, ?, ?)', [
        kind, label, cents, start, end, seats
      ]).lastInsertRowid
    );
    const invoice = `INV-${1000 + line}`;
    this.db.run('INSERT INTO invoices (id, contract_line, issued, cents) VALUES (?, ?, ?, ?)', [invoice, line, issued, cents]);
    this.entry(invoice, issued, `${invoice}: ${label}`, [
      { account: 'Accounts receivable', debit: cents },
      { account: 'Deferred revenue', credit: cents, line }
    ]);
  }

  private get openMonth(): string | null {
    return this.one<{ month: string | null }>('SELECT min(month) AS month FROM periods WHERE closed = 0').month;
  }

  private contractLines(): ContractLine[] {
    return this.all('SELECT id, kind, label, cents, start, end, seats FROM contract_lines ORDER BY id');
  }

  private recognised(line: number, month?: string): number {
    const where = month ? 'AND substr(e.date, 1, 7) = ?' : '';
    return this.one<{ n: number }>(
      `SELECT coalesce(sum(l.credit - l.debit), 0) AS n FROM lines l JOIN entries e ON e.id = l.entry
       WHERE l.account = 'Revenue' AND l.contract_line = ? ${where}`,
      line,
      ...(month ? [month] : [])
    ).n;
  }

  private invoices(): Invoice[] {
    return this.all(
      `SELECT i.id, c.label, i.issued, i.cents,
         i.cents - coalesce((SELECT sum(a.cents) FROM applications a WHERE a.invoice = i.id), 0) AS openCents
       FROM invoices i JOIN contract_lines c ON c.id = i.contract_line ORDER BY i.id`
    );
  }

  openInvoices(): Invoice[] {
    return this.invoices().filter((i) => i.openCents > 0);
  }

  private wire(ref: string): (Wire & { posted: number }) | null {
    return this.one('SELECT ref, date, payer, memo, cents, posted FROM wires WHERE ref = ?', ref);
  }

  waitingWire(): Wire {
    const wire = this.one<Wire | null>('SELECT ref, date, payer, memo, cents FROM wires WHERE posted = 0 ORDER BY date');
    if (!wire) throw new BooksError(409, 'No wire is waiting to be matched.');
    return wire;
  }

  private price(terms: Terms) {
    if (!Number.isInteger(terms.seats) || terms.seats < 1 || terms.seats > 500) {
      throw new BooksError(422, 'Added seats must be a whole number from 1 to 500.');
    }
    if (!isDate(terms.effective) || terms.effective < CONTRACT.start || terms.effective > CONTRACT.end) {
      throw new BooksError(422, `The contract runs from ${CONTRACT.start} to ${CONTRACT.end}. The change has to start in between.`);
    }
    return prorate({ ...terms, seatPriceCents: CONTRACT.seatPriceCents, start: CONTRACT.start, end: CONTRACT.end });
  }

  postChange(o: Terms & { expectedCents: number }): void {
    this.db.transaction(() => {
      if (this.contractLines().some((l) => l.kind === 'seats-added')) throw new BooksError(409, 'This change is already posted.');
      const { cents } = this.price(o);
      if (cents !== o.expectedCents) throw new BooksError(409, `The amount has changed to ${usd(cents)}. Check it and post again.`);
      this.bill('seats-added', `${o.seats} added ${o.seats === 1 ? 'seat' : 'seats'}`, SIGNED_ON, o.effective, cents, CONTRACT.end, o.seats);
      this.receiveWire({ ...WIRE, cents: sum(this.openInvoices().map((i) => i.openCents)) - WIRE_FEE });
    })();
  }

  /** Banks repeat their messages. The reference decides: the same wire is ignored, a changed one is refused. */
  receiveWire(w: Wire): { added: boolean } {
    const known = this.wire(w.ref);
    if (known) {
      if (known.cents !== w.cents || known.date !== w.date) {
        throw new BooksError(409, `${w.ref} is already on file with a different amount or date.`);
      }
      return { added: false };
    }
    this.db.run('INSERT INTO wires (ref, date, payer, memo, cents) VALUES (?, ?, ?, ?, ?)', [w.ref, w.date, w.payer, w.memo, w.cents]);
    return { added: true };
  }

  redeliverWire(): { added: boolean; ref: string } {
    const wire = this.wire(WIRE.ref);
    if (!wire) throw new BooksError(409, 'The bank has not sent this wire yet. Post the change first.');
    return { ...this.receiveWire(wire), ref: wire.ref };
  }

  postWire(match: Match): { alreadyPosted: boolean } {
    let written = 0;
    try {
      return this.db.transaction(() => {
        const wire = this.wire(String(match.ref));
        if (!wire) throw new BooksError(404, 'This wire is not in the books. If the sample data has started again, post the change first.');
        if (wire.posted) return { alreadyPosted: true };
        const wrong = problem(wire.cents, this.openInvoices(), match);
        if (wrong) throw new BooksError(422, wrong);
        for (const a of match.applications) {
          this.db.run('INSERT INTO applications (wire, invoice, cents) VALUES (?, ?, ?)', [wire.ref, a.invoice, a.cents]);
          written++;
        }
        if (match.stopHalfway) throw new StoppedHalfway();
        this.entry(wire.ref, wire.date, `${wire.ref}: ${match.applications.map((a) => a.invoice).join(' and ')} paid`, [
          { account: 'Cash', debit: wire.cents },
          { account: 'Bank fees', debit: match.feeCents },
          { account: 'Accounts receivable', credit: wire.cents + match.feeCents }
        ]);
        this.db.run('UPDATE wires SET posted = 1 WHERE ref = ?', [wire.ref]);
        return { alreadyPosted: false };
      })();
    } catch (e) {
      if (!(e instanceof StoppedHalfway)) throw e;
      const left = this.one<{ n: number }>('SELECT count(*) AS n FROM applications WHERE wire = ?', match.ref).n;
      throw new BooksError(
        409,
        `Stopped after ${written} invoice ${written === 1 ? 'payment' : 'payments'}, before the ledger. ` +
          `All undone: ${left} payments left behind, the invoices are open and the wire is still waiting. Try again.`
      );
    }
  }

  closeMonth(month: string): void {
    this.db.transaction(() => {
      const open = this.openMonth;
      if (!open) throw new BooksError(409, 'Every month of this contract is closed.');
      if (MONTHS.includes(month) && month < open) throw new BooksError(409, `${monthName(month)} is already closed.`);
      if (month !== open) throw new BooksError(409, `${monthName(open)} has to close first.`);
      const end = monthEnd(open);
      const lines = this.contractLines();
      if (SIGNED_ON <= end && !lines.some((l) => l.kind === 'seats-added')) {
        throw new BooksError(409, `${monthName(open)} cannot close: a signed change is not billed yet.`);
      }
      const wire = this.one<Wire | null>('SELECT ref, cents FROM wires WHERE posted = 0 AND date <= ?', end);
      if (wire) throw new BooksError(409, `${monthName(open)} cannot close: wire ${wire.ref} for ${usd(wire.cents)} is not matched.`);
      const due = lines.map((l) => ({ line: l.id, cents: earnedThrough(l, end) - this.recognised(l.id) })).filter((d) => d.cents > 0);
      this.entry(`close-${open}`, end, `Revenue for ${monthName(open)}`, [
        ...due.map((d) => ({ account: 'Deferred revenue' as const, debit: d.cents, line: d.line })),
        ...due.map((d) => ({ account: 'Revenue' as const, credit: d.cents, line: d.line }))
      ]);
      this.db.run('UPDATE periods SET closed = 1 WHERE month = ?', [open]);
      const off = this.ties().find((t) => t.difference !== 0);
      if (off) throw new BooksError(409, `${monthName(open)} cannot close: ${off.label.toLowerCase()} is off by ${usd(Math.abs(off.difference))}.`);
    })();
  }

  private balances(): Record<string, number> {
    const rows = this.all<{ account: string; n: number }>('SELECT account, sum(debit - credit) AS n FROM lines GROUP BY account');
    return Object.fromEntries(
      ACCOUNTS.map((a) => {
        const n = rows.find((r) => r.account === a)?.n ?? 0;
        return [a, n !== 0 && (a === 'Deferred revenue' || a === 'Revenue') ? -n : n];
      })
    );
  }

  /** Left side from the contract, invoices and bank. Right side from the ledger alone. `unbilled` is signed but has no invoice yet. */
  private ties(unbilled?: Line): Tie[] {
    const b = this.balances();
    const lines: Line[] = unbilled ? [...this.contractLines(), unbilled] : this.contractLines();
    const closed = this.one<{ month: string | null }>('SELECT max(month) AS month FROM periods WHERE closed = 1').month;
    const billed = this.one<{ n: number }>("SELECT coalesce(sum(debit), 0) AS n FROM lines WHERE account = 'Accounts receivable'").n;
    const bank = this.one<{ n: number }>('SELECT coalesce(sum(cents), 0) AS n FROM wires').n;
    const wire = this.one<{ ref: string } | null>('SELECT ref FROM wires WHERE posted = 0');
    const earned = closed ? sum(lines.map((l) => earnedThrough(l, monthEnd(closed)))) : 0;
    const rows: [string, string, number, number, string, boolean?][] = [
      ['billed', 'Signed contract value', sum(lines.map((l) => l.cents)), billed, 'Signed change not billed yet'],
      ['open', 'Open invoices', sum(this.invoices().map((i) => i.openCents)), b['Accounts receivable']!, 'Invoices and ledger disagree'],
      ['cash', 'Money at the bank', bank, b['Cash']!, wire ? `${wire.ref} not matched yet` : 'Bank and ledger disagree'],
      ['earned', 'Revenue earned to last close', earned, b['Revenue']!, 'Catch-up, posts with the next close', true]
    ];
    return rows.map(([id, label, source, ledger, reason, planned]) => {
      const difference = source - ledger;
      return { id, label, source, ledger, difference, reason: difference ? reason : '', planned: Boolean(planned && difference) };
    });
  }

  private entries(): Entry[] {
    const lines = this.all<{ entry: number; account: string; debit: number; credit: number }>(
      `SELECT entry, account, sum(debit) AS debit, sum(credit) AS credit FROM lines GROUP BY entry, account, debit > 0 ORDER BY min(rowid)`
    );
    return this.all<{ id: number; date: string; memo: string }>('SELECT id, date, memo FROM entries ORDER BY id DESC').map((e) => ({
      ...e,
      lines: lines.filter((l) => l.entry === e.id).map(({ account, debit, credit }) => ({ account, debit, credit }))
    }));
  }

  state(terms: Terms = SIGNED): State {
    const open = this.openMonth;
    const lines = this.contractLines();
    const added = lines.find((l) => l.kind === 'seats-added');
    const agreed = added ? { seats: added.seats!, effective: added.start } : terms;
    const price = this.price(agreed);
    const shown: (Omit<ContractLine, 'id'> & { id?: number })[] = added
      ? lines
      : [...lines, { kind: 'seats-added', label: `${agreed.seats} added ${agreed.seats === 1 ? 'seat' : 'seats'}`, cents: price.cents, start: agreed.effective, end: CONTRACT.end, seats: agreed.seats }];
    const revenue: RevenueLine[] = shown.map((l) => ({
      kind: l.kind,
      label: l.label,
      earned: MONTHS.map((m) => earnedInMonth(l, m)),
      posted: MONTHS.map((m) => {
        if (!open || m < open) return l.id ? this.recognised(l.id, m) : 0;
        if (m > open) return earnedInMonth(l, m);
        return earnedThrough(l, monthEnd(m)) - (l.id ? this.recognised(l.id) : 0);
      })
    }));
    const change = revenue.at(-1)!;
    const at = open ? MONTHS.indexOf(open) : -1;
    const wire = this.wire(WIRE.ref);
    return {
      stage: !added ? 'change' : !wire?.posted ? 'match' : open === SIGNED_ON.slice(0, 7) ? 'close' : 'done',
      customer: CONTRACT.customer,
      contract: { start: CONTRACT.start, end: CONTRACT.end, seats: CONTRACT.seats, seatPriceCents: CONTRACT.seatPriceCents },
      openMonth: open,
      change: { ...agreed, signedOn: SIGNED_ON, posted: Boolean(added), ...price },
      catchUpCents: at < 0 ? 0 : change.posted[at]! - change.earned[at]!,
      ties: this.ties(added ? undefined : { cents: price.cents, start: agreed.effective, end: CONTRACT.end }),
      revenue: { months: MONTHS.map((month) => ({ month, closed: !open || month < open })), lines: revenue },
      invoices: this.invoices(),
      wire: wire && { ...wire, posted: Boolean(wire.posted) },
      entries: this.entries(),
      balances: this.balances()
    };
  }
}

class StoppedHalfway extends Error {}
