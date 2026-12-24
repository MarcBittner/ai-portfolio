import { FIRST_VERSION, giftFlow, SAFE_VERSION, without } from 'gift-flow';
import type { Guards } from 'gift-flow';
import { formatCents, runCase } from 'money-flow-breaker';
import type { Kind, RunResult } from 'money-flow-breaker';
import { describe, expect, test } from 'vitest';

// The expected results are written by hand, from what the two companies do.

const play = (guards: Guards, point: string, kind: Kind, scenario = 'account') =>
  runCase(giftFlow('test', guards), { scenario, breaks: [{ point, nth: 1, kind }] }, { replay: true });
const sum = (rows: RunResult['end']['ours'], reference: string) =>
  formatCents(rows.filter((r) => r.reference.endsWith(reference)).reduce((n, r) => n + r.cents, 0));

const BUY = 'buy/move the money to the portfolio';
const CHARGE = 'charge/create the charge';

describe('first version', () => {
  test('without a break it does its work', async () => {
    for (const scenario of ['account', 'cash']) {
      const r = await runCase(giftFlow('test', FIRST_VERSION), { scenario, breaks: [] });
      expect(r.problems).toEqual([]);
      expect(r.end.finished).toBe(true);
    }
  });
  test('buy the portfolio, crash after the call: the brokerage has 2,000.00, our records 1,000.00', async () => {
    const r = await play(FIRST_VERSION, BUY, 'crash after the call');
    expect(r.reached).toBe(true);
    expect(sum(r.end.theirs, '/buy')).toBe('2,000.00');
    expect(sum(r.end.ours, '/buy')).toBe('1,000.00');
    expect(r.verdict).toBe('twice');
  });
  test('the answer to the charge is lost: two charges', async () => {
    const r = await play(FIRST_VERSION, CHARGE, 'reply lost');
    expect(r.end.theirs.filter((x) => x.reference.endsWith('/charge'))).toHaveLength(2);
    expect(r.verdict).toBe('twice');
  });
  test('the payout is returned: the page says "Paid", the bank list says returned', async () => {
    const r = await play(FIRST_VERSION, 'handover/payout returned', 'refused later', 'cash');
    expect(r.end.told.text).toMatch(/^Paid/);
    expect(r.end.theirs.find((x) => x.reference.endsWith('/payout'))?.status).toBe('returned');
    expect(r.verdict).toBe('false "done"');
  });
});

describe('keys are not enough', () => {
  test('restart after three days, with keys but no question: two charges', async () => {
    const r = await play(without('askFirst'), CHARGE, 'restart after three days');
    expect(r.end.theirs.filter((x) => x.reference.endsWith('/charge'))).toHaveLength(2);
    expect(r.verdict).toBe('twice');
  });
  test('the same restart with all six safeguards: one charge', async () => {
    const r = await play(SAFE_VERSION, CHARGE, 'restart after three days');
    expect(r.end.theirs.filter((x) => x.reference.endsWith('/charge'))).toHaveLength(1);
    expect(r.verdict).toBe('fine');
  });
});

describe('safe version', () => {
  test('a returned payout was never called paid, and the old entry is reversed, not deleted', async () => {
    const r = await play(SAFE_VERSION, 'handover/payout returned', 'refused later', 'cash');
    const words = r.frames.flatMap((f) => (f.view ? [f.view.told.text] : []));
    expect(words.some((w) => w.startsWith('Paid'))).toBe(false);
    expect(words.some((w) => w.includes('on its way'))).toBe(true);
    expect(r.end.told.text).toBe('The bank sent it back. Your $1,000 is safe. Check the account number.');
    expect(r.end.ours.find((x) => x.reference === 'gift-1/payout')?.status).toBe('reversed');
    expect(r.verdict).toBe('asks a person');
  });
  test('the corrected number starts a new payout and ends with "Paid"', async () => {
    const r = await runCase(
      giftFlow('test', SAFE_VERSION),
      { scenario: 'cash', breaks: [{ point: 'handover/payout returned', nth: 1, kind: 'refused later' }] },
      { answers: ['returned:gift-1/payout=corrected'] },
    );
    expect(r.verdict).toBe('fine');
    expect(r.end.told.text).toMatch(/^Paid/);
    expect(r.frames.find((f) => f.who === 'Person')?.text).toBe('A person answers: Send corrected number');
    expect(r.end.ours.filter((x) => x.reference.includes('payout')).map((x) => [x.reference, x.status])).toEqual([
      ['gift-1/payout', 'reversed'],
      ['gift-1/payout-2', 'posted'],
    ]);
  });
  test.each(['cover', 'contest'])('a disputed gift takes nothing from the student, and "%s" keeps the records balanced', async (action) => {
    const which = { scenario: 'account', breaks: [{ point: 'charge/gift disputed after the portfolio was bought', nth: 1, kind: 'refused later' as const }] };
    const open = await runCase(giftFlow('test', SAFE_VERSION), which);
    expect(open.verdict).toBe('asks a person');
    expect(open.end.questions).toHaveLength(1);
    expect(open.end.questions[0]!.facts).toHaveLength(2);
    expect(open.end.questions[0]!.actions).toHaveLength(2);
    expect(open.end.told.text).toMatch(/^It is yours/);
    const closed = await runCase(giftFlow('test', SAFE_VERSION), which, { answers: [`dispute:gift-1/charge=${action}`] });
    expect(closed.problems).toEqual([]);
    expect(closed.end.questions).toEqual([]);
  });
});
