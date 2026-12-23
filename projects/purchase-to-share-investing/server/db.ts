import { MongoClient, type Collection, type Db, type ObjectId } from 'mongodb';

export type BrokerMode = 'up' | 'down' | 'lost-reply';
export type Status = 'queued' | 'invested' | 'needs-match' | 'skipped' | 'failed';

export interface Account {
  _id: string;
  broker: BrokerMode;
  monthlyCapCents: number;
  rules: Record<string, { amountCents: number; paused: boolean }>;
  learned: Record<string, string>;
  createdAt: Date;
}

export interface Purchase {
  _id?: ObjectId;
  accountId: string;
  bankTxnId: string;
  descriptor: string;
  amountCents: number;
  status: Status;
  note: string;
  brandId?: string;
  investCents?: number;
  trail: { at: Date; step: string; ok: boolean; detail: string }[];
  createdAt: Date;
}

export interface Job {
  _id: ObjectId;
  accountId: string;
  purchaseId: ObjectId;
  state: 'ready' | 'dead' | 'done';
  receives: number;
  availableAt: Date;
  createdAt: Date;
}

export interface BrokerOrder {
  accountId: string;
  clientOrderId: string;
  ticker: string;
  cents: number;
  micro: number;
  createdAt: Date;
}

export interface LedgerEntry extends BrokerOrder {
  brandId: string;
}

export interface Store {
  db: Db;
  accounts: Collection<Account>;
  purchases: Collection<Purchase>;
  jobs: Collection<Job>;
  brokerOrders: Collection<BrokerOrder>;
  ledger: Collection<LedgerEntry>;
  close: () => Promise<void>;
}

const KEEP_SECONDS = 6 * 3600;

export async function connect(url: string, name = 'shopinvest'): Promise<Store> {
  const client = new MongoClient(url);
  await client.connect();
  const db = client.db(name);
  const store: Store = {
    db,
    accounts: db.collection('accounts'),
    purchases: db.collection('purchases'),
    jobs: db.collection('jobs'),
    brokerOrders: db.collection('brokerOrders'),
    ledger: db.collection('ledger'),
    close: () => client.close(),
  };
  await Promise.all([
    store.purchases.createIndex({ accountId: 1, bankTxnId: 1 }, { unique: true }),
    store.brokerOrders.createIndex({ clientOrderId: 1 }, { unique: true }),
    store.ledger.createIndex({ clientOrderId: 1 }, { unique: true }),
    store.jobs.createIndex({ state: 1, availableAt: 1 }),
    ...[store.accounts, store.purchases, store.jobs, store.brokerOrders, store.ledger].map((c) =>
      c.createIndex({ createdAt: 1 }, { expireAfterSeconds: KEEP_SECONDS }),
    ),
  ]);
  return store;
}

export const isDuplicateKey = (e: unknown) => (e as { code?: number }).code === 11000;
