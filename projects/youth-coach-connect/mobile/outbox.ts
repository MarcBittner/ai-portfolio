import type { CoachingRequest, NewRequest } from '../shared/types';

export interface Pending {
  key: string;
  body: NewRequest;
  attempts: number;
}

export type Transport = (pending: Pending) => Promise<CoachingRequest>;

export class Rejected extends Error {}

export type Delivery =
  | { state: 'delivered'; request: CoachingRequest; attempts: number }
  | { state: 'saved'; pending: Pending }
  | { state: 'rejected'; reason: string };

/** The key is made once per message and reused on every retry, so the server can refuse a second copy. */
export async function deliver(pending: Pending, transport: Transport, tries = 3, waitMs = 300): Promise<Delivery> {
  for (let i = 0; i < tries; i++) {
    pending.attempts += 1;
    try {
      return { state: 'delivered', request: await transport(pending), attempts: pending.attempts };
    } catch (err) {
      if (err instanceof Rejected) return { state: 'rejected', reason: err.message };
      if (i < tries - 1) await new Promise((r) => setTimeout(r, waitMs * 2 ** i));
    }
  }
  return { state: 'saved', pending };
}
