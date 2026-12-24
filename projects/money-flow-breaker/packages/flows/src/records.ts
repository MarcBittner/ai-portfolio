import { randomUUID } from 'node:crypto';
import type { Row } from 'money-flow-breaker';
import type { Entry, Job, Question } from './generated/client.js';
import type { TransactionClient } from './generated/internal/prismaNamespace.js';

export type Tx = TransactionClient;
export type Account = 'donor' | 'our pot' | 'portfolio' | 'student account' | 'student bank' | 'reserve' | 'claim at the donor bank';

export interface Movement {
  from: Account;
  to: Account;
  cents: number;
  reference: string;
  memo: string;
  reverses?: string;
}

export async function post(tx: Tx, runId: string, at: Date, m: Movement): Promise<void> {
  const line = { runId, at, movement: randomUUID(), reference: m.reference, memo: m.memo, reverses: m.reverses ?? null };
  await tx.entry.createMany({ data: [{ ...line, account: m.from, cents: -m.cents }, { ...line, account: m.to, cents: m.cents }] });
}

/** A correction is a new movement in the other direction, with a link to the old one. */
export async function reverse(tx: Tx, runId: string, at: Date, reference: string, memo: string): Promise<boolean> {
  const lines = await tx.entry.findMany({ where: { runId, reference, reverses: null }, orderBy: { seq: 'desc' }, take: 2 });
  const from = lines.find((l) => l.cents < 0);
  const to = lines.find((l) => l.cents > 0);
  if (!from || !to) return false;
  await post(tx, runId, at, { from: to.account as Account, to: from.account as Account, cents: to.cents, reference, memo, reverses: to.movement });
  return true;
}

/** Our side of the comparison: one row for each movement that a company made too. */
export function ourRows(entries: Entry[], jobs: Job[], accountStatus: string | null): Row[] {
  const reversed = new Set(entries.map((e) => e.reverses));
  const money = entries
    .filter((e) => e.cents > 0 && !e.reverses && !e.reference.startsWith('own/'))
    .map((e) => ({ reference: e.reference, date: e.at.toISOString().slice(0, 10), cents: e.cents, status: reversed.has(e.movement) ? 'reversed' : 'posted' }));
  const accounts = jobs
    .filter((j) => j.kind === 'account' && j.theirId)
    .map((j) => ({ reference: j.reference, date: '', cents: 0, status: accountStatus ?? 'accepted' }));
  return [...money, ...accounts];
}

const INSTEAD: Record<string, string> = {
  charge: 'Someone gave $1,000 for you. We are waiting for the payment.',
  buy: 'Your portfolio is being set up.',
  account: 'The brokerage is checking your account.',
  move: 'Your portfolio is moving to your own account.',
  link: 'We are linking your bank.',
  payout: 'Your $1,000 is on its way to your bank.',
};

/** The words on the student's phone. They follow from the state of the last request and nothing else. */
export function tell(jobs: Job[], questions: Question[], accountStatus: string | null): { text: string; done: string | null } {
  const job = jobs.at(-1);
  if (!job) return { text: 'No gift yet.', done: null };
  if (job.state === 'failed') return { text: 'Something went wrong. Please write to us.', done: null };
  if (job.state === 'held') return { text: 'We are checking something about your gift. You do not need to do anything.', done: null };
  if (job.state === 'cancelled') return { text: 'The gift was taken back before it was invested.', done: null };
  if (job.state === 'refused') {
    if (job.kind === 'payout') return { text: 'The bank sent it back. Your $1,000 is safe. Check the account number.', done: null };
    if (job.kind === 'charge') return { text: 'The gift did not go through.', done: null };
    return { text: 'The brokerage said no to this step. Your $1,000 is safe, and a person is looking at it.', done: null };
  }
  if (job.kind === 'account' && accountStatus === 'needs document') return { text: 'The brokerage needs a document from you.', done: null };
  if (questions.some((q) => !q.answer && q.jobSeq === job.seq && q.key.startsWith('silent'))) {
    return { text: 'This takes longer than it should. A person is looking at it.', done: null };
  }
  if (job.state === 'confirmed') {
    if (job.kind === 'buy') return { text: 'Your $1,000 portfolio is ready. It becomes yours at 18, when you have finished the program.', done: job.reference };
    if (job.kind === 'move') return { text: 'It is yours. $1,000 is in your own account.', done: job.reference };
    if (job.kind === 'payout') return { text: 'Paid. $1,000 is in your bank.', done: job.reference };
  }
  return { text: INSTEAD[job.kind] ?? '', done: null };
}

export const isFinished = (jobs: Job[]) => {
  const last = jobs.at(-1);
  return last?.state === 'cancelled' || (last?.state === 'confirmed' && (last.kind === 'move' || last.kind === 'payout'));
};
