import type { Collection, Filter, UpdateFilter } from 'mongodb';
import type { PartnerEvent } from './events.ts';
import { exactMinor, floatMinor, type Currency } from './money.ts';

export type Safeguards = {
  idempotentWrites: boolean;
  holdEarlyReversals: boolean;
  exactAmounts: boolean;
  atomicSpend: boolean;
};

export type Account = {
  _id: string;
  balances: Record<Currency, number>;
  seen: string[];
  deposits: { ref: string; minor: number }[];
  reversed: string[];
};

export type Outcome = 'applied' | 'duplicate' | 'declined' | 'held' | 'dropped';

export const emptyAccount = (id: string, balances: Partial<Record<Currency, number>> = {}): Account => ({
  _id: id,
  balances: { USD: 0, GBP: 0, EUR: 0, ...balances },
  seen: [],
  deposits: [],
  reversed: [],
});

export async function apply(
  accounts: Collection<Account>,
  accountId: string,
  event: PartnerEvent,
  guard: Safeguards,
  afterRead: () => Promise<void> = async () => {},
): Promise<Outcome> {
  const minor = (guard.exactAmounts ? exactMinor : floatMinor)(event.amount);
  const before = await accounts.findOne({ _id: accountId });
  if (!before) throw new Error(`unknown account: ${accountId}`);
  await afterRead();
  if (before.seen.includes(event.id)) return 'duplicate';

  // With the safeguard on, the "not seen yet" test is part of the write itself, so two deliveries cannot both pass.
  const unseen: Filter<Account> = guard.idempotentWrites ? { _id: accountId, seen: { $ne: event.id } } : { _id: accountId };
  const balance = `balances.${event.currency}`;
  const write = async (filter: Filter<Account>, update: UpdateFilter<Account>) =>
    (await accounts.updateOne(filter, update)).modifiedCount === 1;

  if (event.type === 'deposit.settled') {
    const applied = await write(
      guard.holdEarlyReversals ? { ...unseen, reversed: { $ne: event.ref } } : unseen,
      { $inc: { [balance]: minor }, $push: { seen: event.id, deposits: { ref: event.ref, minor } } },
    );
    if (applied) return 'applied';
    return (await accounts.findOne({ _id: accountId, seen: event.id })) ? 'duplicate' : 'held';
  }

  if (event.type === 'deposit.reversed') {
    const reverse = () =>
      write({ ...unseen, 'deposits.ref': event.ref }, {
        $inc: { [balance]: -minor },
        $push: { seen: event.id, reversed: event.ref },
      });
    if (await reverse()) return 'applied';
    if (!guard.holdEarlyReversals) return 'dropped';
    const held = await write({ ...unseen, 'deposits.ref': { $ne: event.ref } }, {
      $push: { seen: event.id, reversed: event.ref },
    });
    if (held) return 'held';
    return (await reverse()) ? 'applied' : 'duplicate';
  }

  if (!guard.atomicSpend && before.balances[event.currency] < minor) return 'declined';
  const spent = await write(
    guard.atomicSpend ? { ...unseen, [balance]: { $gte: minor } } : unseen,
    { $inc: { [balance]: -minor }, $push: { seen: event.id } },
  );
  if (spent) return 'applied';
  return (await accounts.findOne({ _id: accountId, seen: event.id })) ? 'duplicate' : 'declined';
}
