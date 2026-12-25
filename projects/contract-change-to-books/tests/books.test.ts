import { beforeEach, expect, test } from 'bun:test';
import { Books, BooksError } from '../src/lib/server/books';

let books: Books;
beforeEach(() => {
  books = new Books();
});

const SEATS = { seats: 6, effective: '2026-09-16' };
const WIRE = 'WIRE-7741';
const postChange = () => books.postChange({ ...SEATS, expectedCents: 211_068 });
const fullMatch = {
  ref: WIRE,
  applications: [
    { invoice: 'INV-1002', cents: 185_000 },
    { invoice: 'INV-1003', cents: 211_068 }
  ],
  feeCents: 2_500
};
const tie = (id: string) => books.state().ties.find((t) => t.id === id)!;
const refused = (fn: () => unknown, status: BooksError['status'], text: RegExp) => {
  let error: unknown;
  try {
    fn();
  } catch (e) {
    error = e;
  }
  expect(error).toBeInstanceOf(BooksError);
  expect((error as BooksError).status).toBe(status);
  expect((error as BooksError).message).toMatch(text);
};

test('the signed change shows as signed but not billed until it is posted', () => {
  expect(tie('billed').difference).toBe(211_068);
  postChange();
  expect(tie('billed').difference).toBe(0);
});

test('what the signed change earned in closed months is missing from the ledger before and after billing', () => {
  expect(tie('earned').difference).toBe(29_589);
  postChange();
  expect(tie('earned').difference).toBe(29_589);
});

test('a change that starts in the open month owes nothing to closed months', () => {
  expect(books.state({ seats: 6, effective: '2026-10-01' }).ties.find((t) => t.id === 'earned')!.difference).toBe(0);
});

test('a change that starts in a closed month leaves that month alone and catches up in the open one', () => {
  const before = books.state().revenue;
  postChange();
  const { revenue } = books.state();
  const added = revenue.lines.find((l) => l.kind === 'seats-added')!;
  const at = (month: string) => revenue.months.findIndex((m) => m.month === month);
  expect(added.earned[at('2026-09')]).toBe(29_589);
  expect(added.posted[at('2026-09')]).toBe(0);
  expect(added.posted[at('2026-10')]).toBe(29_589 + added.earned[at('2026-10')]!);
  expect(added.posted.reduce((a, b) => a + b, 0)).toBe(211_068);
  expect(revenue.lines[0]!.posted).toEqual(before.lines[0]!.posted);
});

test('the preview uses the same numbers the posting uses', () => {
  const preview = books.state({ seats: 9, effective: '2026-08-03' });
  books.postChange({ seats: 9, effective: '2026-08-03', expectedCents: preview.change.cents });
  const after = books.state();
  expect(after.revenue).toEqual(preview.revenue);
  expect(after.invoices.at(-1)!.cents).toBe(preview.change.cents);
});

test('a change is posted once, and only at the amount the reader saw', () => {
  refused(() => books.postChange({ ...SEATS, expectedCents: 1 }), 409, /amount has changed/i);
  refused(() => books.postChange({ seats: 0, effective: '2026-09-16', expectedCents: 0 }), 422, /seats/i);
  refused(() => books.postChange({ seats: 6, effective: '2027-01-01', expectedCents: 0 }), 422, /contract runs/i);
  postChange();
  refused(postChange, 409, /already posted/i);
  expect(books.state().invoices).toHaveLength(3);
});

test('a posting that stops halfway leaves nothing behind and works on the next try', () => {
  postChange();
  const before = books.state();
  refused(() => books.postWire({ ...fullMatch, stopHalfway: true }), 409, /2 invoice payments.*undone/i);
  expect(books.state()).toEqual(before);
  books.postWire(fullMatch);
  expect(tie('open').ledger).toBe(0);
  expect(tie('cash').difference).toBe(0);
});

test('the same wire delivered or posted again changes nothing', () => {
  postChange();
  books.postWire(fullMatch);
  const before = books.state();
  expect(books.redeliverWire().added).toBe(false);
  expect(books.postWire(fullMatch).alreadyPosted).toBe(true);
  expect(books.state()).toEqual(before);
});

test('a wire that comes back under its old reference with another amount is refused', () => {
  postChange();
  const wire = books.state().wire!;
  refused(() => books.receiveWire({ ...wire, cents: wire.cents + 1 }), 409, /different/i);
});

test('a match that does not add up is refused', () => {
  postChange();
  refused(() => books.postWire({ ...fullMatch, feeCents: 0 }), 422, /come to/i);
  const over = [{ invoice: 'INV-1002', cents: 185_001 }, { invoice: 'INV-1003', cents: 211_067 }];
  refused(() => books.postWire({ ...fullMatch, applications: over }), 422, /open/i);
  const twice = [{ invoice: 'INV-1002', cents: 185_000 }, { invoice: 'INV-1002', cents: 211_068 }];
  refused(() => books.postWire({ ...fullMatch, applications: twice }), 422, /twice/i);
  refused(() => books.postWire({ ...fullMatch, ref: 'WIRE-0' }), 404, /not in the books/i);
});

test('a bank fee above the limit is not a bank fee', () => {
  postChange();
  const wire = books.state().wire!;
  const applications = [{ invoice: 'INV-1002', cents: 185_000 }, { invoice: 'INV-1003', cents: 211_068 }];
  const big = wire.cents - 10_000;
  books.db.run('UPDATE wires SET cents = ?', [big]);
  refused(() => books.postWire({ ref: WIRE, applications, feeCents: 12_500 }), 422, /fee/i);
});

test('a month closes only when nothing is waiting, then takes no more entries', () => {
  refused(() => books.closeMonth('2026-10'), 409, /signed change/i);
  postChange();
  refused(() => books.closeMonth('2026-10'), 409, /wire/i);
  books.postWire(fullMatch);
  refused(() => books.closeMonth('2026-11'), 409, /october/i);
  books.closeMonth('2026-10');
  expect(books.state().ties.every((t) => t.difference === 0)).toBe(true);
  refused(() => books.closeMonth('2026-10'), 409, /october is already closed/i);
  expect(() => books.db.run("INSERT INTO entries (source, date, memo) VALUES ('x', '2026-10-31', 'late')")).toThrow(/closed/);
  expect(() => books.db.run('UPDATE lines SET debit = 1')).toThrow(/reversed, not changed/);
  expect(() => books.db.run('DELETE FROM entries')).toThrow(/reversed, not changed/);
});

test('one cent of disagreement stops the close and the month stays open', () => {
  postChange();
  books.postWire(fullMatch);
  books.db.run("UPDATE invoices SET cents = cents + 1 WHERE id = 'INV-1003'");
  const before = books.state();
  refused(() => books.closeMonth('2026-10'), 409, /open invoices.*\$0\.01/i);
  expect(books.state()).toEqual(before);
});

test('by year end every contract dollar is revenue and nothing is left deferred', () => {
  postChange();
  books.postWire(fullMatch);
  for (const m of ['2026-10', '2026-11', '2026-12']) books.closeMonth(m);
  const s = books.state();
  expect(s.balances['Deferred revenue']).toBe(0);
  expect(s.balances['Revenue']).toBe(1_200_000 + 185_000 + 211_068);
  expect(s.stage).toBe('done');
  refused(() => books.closeMonth('2027-01'), 409, /every month/i);
});

test('reset brings the sample back', () => {
  const fresh = books.state();
  postChange();
  books.reset();
  expect(books.state()).toEqual(fresh);
});
