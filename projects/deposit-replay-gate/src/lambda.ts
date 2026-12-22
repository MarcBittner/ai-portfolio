import { MongoClient, type Collection } from 'mongodb';
import type { Account, Safeguards } from './handler.ts';
import { receive } from './receive.ts';
import release from '../release.json' with { type: 'json' };

type Batch = { Records: { messageId: string; body: string; messageAttributes: Record<string, { stringValue?: string }> }[] };

export async function consume(batch: Batch, accounts: Collection<Account>, secret: string, guard: Safeguards) {
  const batchItemFailures: { itemIdentifier: string }[] = [];
  for (const r of batch.Records) {
    try {
      const done = await receive(accounts, r.body, r.messageAttributes.signature?.stringValue ?? '', secret, guard);
      if (done.status !== 200) batchItemFailures.push({ itemIdentifier: r.messageId });
    } catch {
      batchItemFailures.push({ itemIdentifier: r.messageId });
    }
  }
  return { batchItemFailures };
}

let client: MongoClient | undefined;

export async function handler(batch: Batch) {
  client ??= new MongoClient(process.env.MONGO_URL!);
  return consume(batch, client.db().collection<Account>('accounts'), process.env.PARTNER_SECRET!, release);
}
