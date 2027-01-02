import type { Point } from '../../src/core/types.js';

export type Split = 'bidders' | 'houses';

export interface Sale {
  house: number;
  address: string;
  outcome: 'reopen' | 'stand' | 'person';
  word: string;
  role: string | null;
  question: string | null;
  reason: string;
  timeline: Point[];
}

export interface Afternoon {
  runId: string;
  split: Split;
  houses: number;
  bids: number;
  stoppedAt: number | null;
  headline: string;
  held: string;
  after: string;
  sales: Sale[];
  compare: { split: Split; houses: number; stoppedAt: number | null }[];
}

export interface Plan {
  sentAt: string;
  owner: string;
  record: string;
  note: string;
}

async function ask<T>(query: string, variables: Record<string, string>): Promise<T> {
  const response = await fetch('/graphql', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ query, variables }),
    signal: AbortSignal.timeout(15_000),
  });
  const body = (await response.json()) as { data?: T; errors?: { message: string }[] };
  if (body.errors?.[0]) throw new Refused(body.errors[0].message);
  if (!body.data) throw new Error('empty answer');
  return body.data;
}

/** The server said no, in words a person can act on. */
export class Refused extends Error {}

export const runAfternoon = async (split: Split) =>
  (
    await ask<{ afternoon: Afternoon }>(
      `query($split: Split!) { afternoon(split: $split) {
        runId split houses bids stoppedAt headline held after compare { split houses stoppedAt }
        sales { house address outcome word role question reason
          timeline { at time bidder amount money accepted mark end endText } }
      } }`,
      { split },
    )
  ).afternoon;

export const sendPlan = async (runId: string) =>
  (await ask<{ sendPlan: Plan }>('mutation($runId: ID!) { sendPlan(runId: $runId) { sentAt owner record note } }', { runId })).sendPlan;
