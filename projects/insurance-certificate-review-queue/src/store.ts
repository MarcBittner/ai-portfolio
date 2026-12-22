import { MongoClient, type Db } from 'mongodb';
import { CUSTOMERS, generate, type Customer, type Submission, type Vendor } from './data.ts';

export const QUEUE_INDEX = 'customer_status_start';

export function collections(db: Db) {
  return {
    customers: db.collection<Customer>('customers'),
    vendors: db.collection<Vendor>('vendors'),
    submissions: db.collection<Submission>('submissions'),
  };
}

export async function connect(url: string, dbName: string) {
  const client = new MongoClient(url, { serverSelectionTimeoutMS: 30_000, maxPoolSize: 10 });
  await client.connect();
  return { client, db: client.db(dbName) };
}

export async function seed(db: Db, today = new Date()) {
  const c = collections(db);
  await db.dropDatabase();
  const { vendors, submissions } = generate(today);
  await c.customers.insertMany(CUSTOMERS.map((x) => ({ ...x })));
  await c.vendors.insertMany(vendors);
  await c.submissions.insertMany(submissions);
  await c.submissions.createIndex({ customerId: 1, status: 1, startsOn: 1, _id: 1 }, { name: QUEUE_INDEX });
}
