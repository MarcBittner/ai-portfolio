import type { Collection } from 'mongodb';
import { parseEvent, verify } from './events.ts';
import { apply, type Account, type Outcome, type Safeguards } from './handler.ts';

export type Received = { status: 200; outcome: Outcome } | { status: 400 | 401; error: string };

export async function receive(
  accounts: Collection<Account>,
  raw: string,
  signature: string,
  secret: string,
  guard: Safeguards,
): Promise<Received> {
  if (!verify(raw, signature, secret)) return { status: 401, error: 'bad signature' };
  let event;
  try {
    event = parseEvent(raw);
  } catch {
    return { status: 400, error: 'not a partner event' };
  }
  if (!(await accounts.findOne({ _id: event.account }))) return { status: 400, error: 'unknown account' };
  return { status: 200, outcome: await apply(accounts, event.account, event, guard) };
}
