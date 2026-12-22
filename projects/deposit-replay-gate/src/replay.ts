import { randomUUID } from 'node:crypto';
import type { Collection } from 'mongodb';
import { apply, emptyAccount, type Account, type Outcome, type Safeguards } from './handler.ts';
import { format } from './money.ts';
import { scenarios } from './scenarios.ts';

export type Result = {
  key: keyof Safeguards;
  title: string;
  traffic: string;
  expected: string;
  got: string;
  outcomes: Outcome[];
  differenceMinor: number;
  pass: boolean;
};

// Holds every delivery after its read until all have read, so a collision happens on every run, not by luck.
function barrier(parties: number) {
  let open: () => void;
  const all = new Promise<void>((done) => (open = done));
  let arrived = 0;
  return () => {
    if (++arrived === parties) open();
    return all;
  };
}

export async function replay(accounts: Collection<Account>, guard: Safeguards) {
  const results: Result[] = [];
  for (const s of scenarios) {
    const id = `replay_${randomUUID()}`;
    await accounts.insertOne(emptyAccount(id, { [s.currency]: s.opening }));
    const outcomes: Outcome[] = [];
    for (const batch of s.batches) {
      const together = barrier(batch.length);
      outcomes.push(...(await Promise.all(batch.map((e) => apply(accounts, id, e, guard, together)))));
    }
    const account = await accounts.findOne({ _id: id });
    await accounts.deleteOne({ _id: id });
    const got = account!.balances[s.currency];
    results.push({
      key: s.key,
      title: s.title,
      traffic: s.traffic,
      expected: format(s.currency, s.expected),
      got: format(s.currency, got),
      outcomes,
      differenceMinor: got - s.expected,
      pass: got === s.expected,
    });
  }
  return { results, failed: results.filter((r) => !r.pass).length, ready: results.every((r) => r.pass) };
}

export function safeguards(input: unknown): Safeguards {
  const v = (input ?? {}) as Record<string, unknown>;
  return {
    idempotentWrites: v.idempotentWrites === true,
    holdEarlyReversals: v.holdEarlyReversals === true,
    exactAmounts: v.exactAmounts === true,
    atomicSpend: v.atomicSpend === true,
  };
}
