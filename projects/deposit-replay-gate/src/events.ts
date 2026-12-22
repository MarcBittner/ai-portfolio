import { createHmac, timingSafeEqual } from 'node:crypto';
import type { Currency } from './money.ts';

export type PartnerEvent = {
  id: string;
  type: 'deposit.settled' | 'deposit.reversed' | 'card.authorization';
  account: string;
  currency: Currency;
  amount: string;
  ref: string;
};

export const sign = (raw: string, secret: string) => createHmac('sha256', secret).update(raw).digest('hex');

export function verify(raw: string, signature: string, secret: string): boolean {
  const want = Buffer.from(sign(raw, secret));
  const got = Buffer.from(signature);
  return want.length === got.length && timingSafeEqual(want, got);
}

export function parseEvent(raw: string): PartnerEvent {
  const e = JSON.parse(raw) as PartnerEvent;
  const ok =
    e !== null &&
    typeof e === 'object' &&
    [e.id, e.account, e.amount, e.ref].every((v) => typeof v === 'string' && v.length > 0 && v.length <= 80) &&
    ['deposit.settled', 'deposit.reversed', 'card.authorization'].includes(e.type) &&
    ['USD', 'GBP', 'EUR'].includes(e.currency);
  if (!ok) throw new Error('not a partner event');
  return e;
}
