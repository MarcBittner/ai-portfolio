import type DataLoader from 'dataloader';
import { buildSchema, GraphQLError } from 'graphql';
import type { Db } from 'mongodb';
import { day, type Submission, type Vendor } from './data.ts';
import { decide, load, ReviewError } from './review.ts';
import { evaluate } from './rules.ts';
import { measure, vendorLoader } from './speed.ts';
import { collections, seed } from './store.ts';

export const schema = buildSchema(`
  type Customer { id: ID! name: String! rules: [String!]! }
  type Vendor { name: String! trade: String! broker: String! }
  type Check { requirement: String! needed: String! found: String! ok: Boolean! fix: String }
  type Event { at: String! text: String! }
  type Submission {
    id: ID! version: Int! status: String! problems: Int! receivedOn: String! startsOn: String! daysToStart: Int!
    vendor: Vendor! checks: [Check!]! history: [Event!]! correction: String
  }
  type Queue { waiting: Int! withProblems: Int! startingThisWeek: Int! rows: [Submission!]! }
  type Plan { label: String! documentsRead: Int! rows: Int! millis: Int! }
  type Speed { plans: [Plan!]! vendorLookups: Int! batchedQueries: Int! }
  enum Filter { ALL PROBLEMS CLEAN DECIDED }
  type Query {
    customers: [Customer!]!
    queue(customerId: ID!, filter: Filter = ALL): Queue!
    submission(customerId: ID!, id: ID!): Submission!
    speed(customerId: ID!): Speed!
  }
  type Mutation {
    approve(customerId: ID!, id: ID!, version: Int!, reason: String = ""): Submission!
    returnToBroker(customerId: ID!, id: ID!, version: Int!, note: String = ""): Submission!
    reset: Boolean!
  }
`);

export interface Context {
  db: Db;
  vendors: DataLoader<string, Vendor>;
}

export const context = (db: Db): Context => ({ db, vendors: vendorLoader(db) });

function view(s: Submission, ctx: Context) {
  const today = day(new Date(), 0);
  return {
    ...s,
    id: s._id,
    daysToStart: Math.round((Date.parse(s.startsOn) - Date.parse(today)) / 86_400_000),
    history: s.history.map((e) => ({ at: e.at.toISOString(), text: e.text })),
    vendor: () => ctx.vendors.load(s.vendorId),
    checks: async () => {
      const customer = await collections(ctx.db).customers.findOne({ _id: s.customerId });
      return evaluate(s, customer!, s.startsOn);
    },
  };
}

async function guarded<T>(work: () => Promise<T>): Promise<T> {
  try {
    return await work();
  } catch (e) {
    if (e instanceof ReviewError) throw new GraphQLError(e.message);
    throw e;
  }
}

type Id = { customerId: string; id: string };

const one = async (a: Id, ctx: Context) => view((await load(ctx.db, a.customerId, a.id)).submission, ctx);

export const root = {
  customers: async (_: unknown, ctx: Context) =>
    (await collections(ctx.db).customers.find().sort({ name: 1 }).toArray()).map((c) => ({
      id: c._id,
      name: c.name,
      rules: evaluate({ holderName: c.holderName, policies: [] }, c, '').map((x) => `${x.requirement}: ${x.needed}`),
    })),

  queue: async ({ customerId, filter }: { customerId: string; filter: string }, ctx: Context) => {
    const subs = collections(ctx.db).submissions;
    const pending = { customerId, status: 'pending' as const };
    const match =
      filter === 'DECIDED'
        ? { customerId, status: { $in: ['approved', 'exception', 'returned'] as Submission['status'][] }, version: { $gt: 0 }, 'history.1': { $exists: true } }
        : filter === 'PROBLEMS'
          ? { ...pending, problems: { $gt: 0 } }
          : filter === 'CLEAN'
            ? { ...pending, problems: 0 }
            : pending;
    const [rows, waiting, withProblems, startingThisWeek] = await Promise.all([
      subs.find(match).sort({ startsOn: 1, _id: 1 }).limit(50).toArray(),
      subs.countDocuments(pending),
      subs.countDocuments({ ...pending, problems: { $gt: 0 } }),
      subs.countDocuments({ ...pending, startsOn: { $lte: day(new Date(), 7) } }),
    ]);
    return { waiting, withProblems, startingThisWeek, rows: rows.map((s) => view(s, ctx)) };
  },

  submission: (a: Id, ctx: Context) => guarded(() => one(a, ctx)),

  speed: ({ customerId }: { customerId: string }, ctx: Context) => measure(ctx.db, customerId),

  approve: (a: Id & { version: number; reason: string }, ctx: Context) =>
    guarded(async () => {
      await decide(ctx.db, { ...a, kind: 'approve', note: a.reason });
      return one(a, ctx);
    }),

  returnToBroker: (a: Id & { version: number; note: string }, ctx: Context) =>
    guarded(async () => {
      await decide(ctx.db, { ...a, kind: 'return' });
      return one(a, ctx);
    }),

  reset: async (_: unknown, ctx: Context) => {
    await seed(ctx.db);
    return true;
  },
};
