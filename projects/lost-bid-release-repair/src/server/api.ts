import { buildSchema, GraphQLError, graphql, Kind, parse } from 'graphql';
import { PLAN_OWNER, record } from '../core/record.js';
import { play } from '../core/view.js';
import type { Split } from '../core/types.js';
import type { Store } from './store.js';

export const schema = buildSchema(`
  enum Split { bidders houses }
  type Point { at: String!, time: Int!, bidder: Int!, amount: Int!, money: String!, accepted: Boolean!, mark: String, end: Int!, endText: String! }
  type Sale { house: Int!, address: String!, outcome: String!, word: String!, rule: Int!, amount: Int, role: String, question: String, reason: String!, timeline: [Point!]! }
  type Choice { split: Split!, houses: Int!, stoppedAt: Int }
  type Afternoon {
    compare: [Choice!]!
    runId: ID!, split: Split!, houses: Int!, bids: Int!, stoppedAt: Int, headline: String!, held: String!, after: String!,
    lostBids: Int!, lostHouses: Int!, sales: [Sale!]!
  }
  type Plan { runId: ID!, sentAt: String!, owner: String!, record: String!, note: String! }
  type Query { afternoon(split: Split!): Afternoon! }
  type Mutation { sendPlan(runId: ID!): Plan! }
`);

export const NO_RUN = 'There is no such run. Press “Run the afternoon” again, then send the plan.';
export const NOT_STOPPED = 'This run was not stopped, so there is no plan to send.';

function root(store: Store, now: () => Date) {
  return {
    afternoon({ split }: { split: Split }) {
      const { view, run } = play(split);
      store.logBids(run);
      const compare = (['bidders', 'houses'] as const).map((s) => {
        const v = play(s).view;
        return { split: s, houses: v.lostHouses, stoppedAt: v.stoppedAt };
      });
      return { ...view, compare, runId: store.add(split, view.stoppedAt) };
    },
    sendPlan({ runId }: { runId: string }) {
      const known = store.get(runId);
      if (!known) throw new GraphQLError(NO_RUN);
      if (known.stoppedAt === null) throw new GraphQLError(NOT_STOPPED);
      if (!known.sentAt) store.send(runId, now().toISOString(), record(play(known.split)));
      const sent = store.get(runId)!;
      return {
        runId,
        sentAt: sent.sentAt,
        owner: PLAN_OWNER,
        record: sent.record,
        note: 'Nothing was really sent: this is a demo with a made-up sales desk.',
      };
    },
  };
}

/** One operation with one field, so that one request cannot ask for the work many times over. */
function oneField(query: string): boolean {
  const doc = parse(query, { maxTokens: 400 });
  const [op, ...rest] = doc.definitions;
  return rest.length === 0 && op?.kind === Kind.OPERATION_DEFINITION && op.selectionSet.selections.length === 1 && op.selectionSet.selections[0]?.kind === Kind.FIELD;
}

export async function answer(store: Store, body: unknown, now: () => Date = () => new Date()) {
  const { query, variables } = (body ?? {}) as { query?: unknown; variables?: unknown };
  const refused = (message: string) => ({ errors: [{ message }] });
  if (typeof query !== 'string' || query.length > 2000) return refused('Send a GraphQL query of at most 2000 characters.');
  try {
    if (!oneField(query)) return refused('Send one operation with one field.');
  } catch {
    return refused('The query could not be read.');
  }
  const result = await graphql({
    schema,
    source: query,
    rootValue: root(store, now),
    variableValues: typeof variables === 'object' && variables !== null ? (variables as Record<string, unknown>) : {},
  });
  return { data: result.data, ...(result.errors ? { errors: result.errors.map((e) => ({ message: e.message })) } : {}) };
}
