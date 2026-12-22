import type { PartnerEvent } from './events.ts';
import type { Currency } from './money.ts';
import type { Safeguards } from './handler.ts';

export type Scenario = {
  key: keyof Safeguards;
  title: string;
  traffic: string;
  currency: Currency;
  opening: number;
  expected: number;
  // Deliveries in one batch arrive at the same moment; batches arrive one after another.
  batches: PartnerEvent[][];
};

const event = (
  id: string,
  type: PartnerEvent['type'],
  currency: Currency,
  amount: string,
  ref: string,
): PartnerEvent => ({ id, type, currency, amount, ref, account: 'acct_ada' });

const deposit = event('evt_101', 'deposit.settled', 'USD', '250.00', 'dep_7001');
const early = event('evt_202', 'deposit.reversed', 'EUR', '120.00', 'dep_7002');

export const scenarios: Scenario[] = [
  {
    key: 'idempotentWrites',
    title: 'Partner times out and sends one deposit three times',
    traffic: 'USD 250.00 deposit, 3 copies at the same moment',
    currency: 'USD',
    opening: 0,
    expected: 25000,
    batches: [[deposit, deposit, deposit]],
  },
  {
    key: 'holdEarlyReversals',
    title: 'Bank reversal arrives before the deposit it cancels',
    traffic: 'Reversal of EUR 120.00, then the EUR 120.00 deposit',
    currency: 'EUR',
    opening: 0,
    expected: 0,
    batches: [[early], [event('evt_201', 'deposit.settled', 'EUR', '120.00', 'dep_7002')]],
  },
  {
    key: 'exactAmounts',
    title: 'Deposit with pence',
    traffic: 'GBP 19.99 deposit',
    currency: 'GBP',
    opening: 0,
    expected: 1999,
    batches: [[event('evt_301', 'deposit.settled', 'GBP', '19.99', 'dep_7003')]],
  },
  {
    key: 'atomicSpend',
    title: 'Two virtual card payments hit one balance together',
    traffic: 'USD 50.00 available, two USD 40.00 card payments at once',
    currency: 'USD',
    opening: 5000,
    expected: 1000,
    batches: [[
      event('evt_401', 'card.authorization', 'USD', '40.00', 'card_1'),
      event('evt_402', 'card.authorization', 'USD', '40.00', 'card_2'),
    ]],
  },
];
