import DataLoader from 'dataloader';
import type { Db } from 'mongodb';
import type { Vendor } from './data.ts';
import { collections, QUEUE_INDEX } from './store.ts';

export function vendorLoader(db: Db, onQuery: () => void = () => {}) {
  return new DataLoader<string, Vendor>(async (ids) => {
    onQuery();
    const found = await collections(db).vendors.find({ _id: { $in: [...ids] } }).toArray();
    const byId = new Map(found.map((v) => [v._id, v]));
    return ids.map((id) => byId.get(id) ?? new Error(`No vendor ${id}`));
  });
}

export async function measure(db: Db, customerId: string) {
  const c = collections(db);
  const queue = () => c.submissions.find({ customerId, status: 'pending' }).sort({ startsOn: 1, _id: 1 });
  const plan = async (label: string, hint: string | { $natural: 1 }) => {
    const out = await queue().hint(hint).explain('executionStats');
    const s = out.executionStats as { nReturned: number; totalDocsExamined: number; executionTimeMillis: number };
    return { label, documentsRead: s.totalDocsExamined, rows: s.nReturned, millis: s.executionTimeMillis };
  };
  const plans = [await plan('Without the index', { $natural: 1 }), await plan('With the index', QUEUE_INDEX)];

  const ids = (await queue().toArray()).map((s) => s.vendorId);
  let batched = 0;
  const loader = vendorLoader(db, () => batched++);
  await Promise.all(ids.map((id) => loader.load(id)));
  return { plans, vendorLookups: ids.length, batchedQueries: batched };
}
