import { expect, test } from 'vitest';
import { money, summary, type State } from './model';

test('counts what is left to do', () => {
  const state = {
    sampleFeed: '',
    receipts: [{ status: 'matched' }, { status: 'approved' }, { status: 'review' }, { status: 'rejected' }],
    charges: [{ receipt_id: 1, exported: 0 }, { receipt_id: 2, exported: 1 }, { receipt_id: null, exported: 0 }],
  } as unknown as State;
  expect(summary(state)).toEqual({ matched: 2, review: 1, missing: 1, toExport: 1 });
});

test('money shows cents and says when nothing was read', () => {
  expect(money(1840)).toBe('18.40 USD');
  expect(money(null)).toBe('not read');
});
