import { NoAnswer } from 'money-flow-breaker';
import { z } from 'zod';
import { EventShape, Refused, ReplyShape } from './companies.js';
import type { Broker, Payments } from './companies.js';

/** The same two companies, called over HTTP. A refusal is 422. Everything unclear is "no answer". */
export function companiesOverHttp(base: string, timeoutMs = 10_000): { payments: Payments; broker: Broker } {
  async function ask<T>(path: string, shape: z.ZodType<T>, body?: unknown): Promise<T> {
    let response: Response;
    let data: unknown;
    try {
      response = await fetch(`${base}/${path}`, {
        signal: AbortSignal.timeout(timeoutMs),
        ...(body === undefined ? {} : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }),
      });
      data = await response.json();
    } catch {
      throw new NoAnswer(path);
    }
    if (response.status === 422) throw new Refused(z.object({ message: z.string() }).parse(data).message);
    if (!response.ok) throw new NoAnswer(path);
    return shape.parse(data);
  }
  const search = (company: string) => ({
    find: async (reference: string) => (await ask(`${company}/find?reference=${encodeURIComponent(reference)}`, z.object({ found: ReplyShape.nullable() }))).found,
    events: async (reference: string) => (await ask(`${company}/events?reference=${encodeURIComponent(reference)}`, z.object({ events: z.array(EventShape) }))).events,
  });
  return {
    payments: { ...search('payments'), charge: (o) => ask('payments/charge', ReplyShape, o) },
    broker: {
      ...search('brokerage'),
      move: (o) => ask('brokerage/move', ReplyShape, o),
      openAccount: (o) => ask('brokerage/account', ReplyShape, o),
      linkBank: (o) => ask('brokerage/link', ReplyShape, o),
      payOut: (o) => ask('brokerage/payout', ReplyShape, o),
    },
  };
}
