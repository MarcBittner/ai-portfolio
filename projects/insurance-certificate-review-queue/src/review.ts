import type { Db } from 'mongodb';
import type { Customer, Submission } from './data.ts';
import { correctionRequest, evaluate } from './rules.ts';
import { collections } from './store.ts';

export class ReviewError extends Error {}

export interface Decision {
  customerId: string;
  id: string;
  version: number;
  kind: 'approve' | 'return';
  note: string;
}

export async function load(db: Db, customerId: string, id: string): Promise<{ submission: Submission; customer: Customer }> {
  const c = collections(db);
  const [submission, customer] = await Promise.all([
    c.submissions.findOne({ _id: id, customerId }),
    c.customers.findOne({ _id: customerId }),
  ]);
  if (!submission || !customer) throw new ReviewError('Certificate not found.');
  return { submission, customer };
}

export async function decide(db: Db, d: Decision): Promise<void> {
  const { submission, customer } = await load(db, d.customerId, d.id);
  const checks = evaluate(submission, customer, submission.startsOn);
  const failed = checks.filter((x) => !x.ok).length;
  const note = d.note.trim().slice(0, 500);
  if (d.kind === 'approve' && failed && note.length < 10) {
    throw new ReviewError(`${failed} ${failed === 1 ? 'check fails' : 'checks fail'}. Write the reason for the exception (10 characters or more).`);
  }
  if (d.kind === 'return' && !failed && !note) throw new ReviewError('Every check passes. Write what the broker has to correct.');

  const vendor = await collections(db).vendors.findOne({ _id: submission.vendorId });
  const status = d.kind === 'return' ? 'returned' : failed ? 'exception' : 'approved';
  const text = {
    approved: 'Approved. The vendor is cleared for site.',
    exception: `Approved by exception with ${failed} failed: ${note}`,
    returned: 'Returned to the broker with a correction request.',
  }[status];
  const res = await collections(db).submissions.updateOne(
    { _id: d.id, customerId: d.customerId, status: 'pending', version: d.version },
    {
      $set: { status, correction: d.kind === 'return' ? correctionRequest(vendor?.name ?? 'the vendor', checks, note) : null },
      $inc: { version: 1 },
      $push: { history: { at: new Date(), text } },
    },
  );
  if (!res.modifiedCount) throw new ReviewError('Someone else already decided this certificate. Reload to see their decision.');
}
