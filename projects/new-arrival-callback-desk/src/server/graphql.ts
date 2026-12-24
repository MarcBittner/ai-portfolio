import { createSchema, createYoga } from "graphql-yoga";
import { GraphQLError } from "graphql";
import type pg from "pg";
import { reset } from "./db";
import { Desk, Refusal, type Outcome } from "./desk";
import { onTheWay, type Order } from "./turns";

const typeDefs = /* GraphQL */ `
  enum Group { BROKEN UPDATE NOW HELD WAITS NOT_NOW }
  enum Order { ASKED_FIRST BUYS_MOST }
  enum Answer { YES NO STOP }
  type Piece { sku: ID! name: String! size: String! priceCents: Int! here: Int! promised: Int! onTheWay: Int! elsewhere: Int! }
  type Client { id: Int! name: String! spendCents: Int! }
  type Row { client: Client! piece: Piece! group: Group! reason: String! offerId: Int arrives: String lastText: String }
  type Desk { now: String! store: String! otherStore: String! order: Order! ai: Boolean! pieces: [Piece!]! rows: [Row!]! log: [String!]! }
  type Flag { quote: String! problem: String! }
  type Draft { text: String! writer: String! note: String! }
  type Outcome { ok: Boolean! message: String! flags: [Flag!]! desk: Desk! }
  type Query {
    desk: Desk!
    draft(clientId: Int!, sku: ID!, useAi: Boolean!): Draft!
    check(clientId: Int!, sku: ID!, text: String!): [Flag!]!
  }
  type Mutation {
    send(clientId: Int!, sku: ID!, text: String!): Outcome!
    moveFromOtherStore(offerId: Int!): Outcome!
    clientReplies(offerId: Int!, answer: Answer!): Outcome!
    reportStock(sourceId: ID!, sku: ID!, change: Int!): Outcome!
    nextDay: Outcome!
    setOrder(order: Order!): Outcome!
    addRequest(name: String!, sku: ID!, askedOn: String!, textsOk: Boolean!, spend: Float!): Outcome!
    resetSampleData: Outcome!
  }
`;

export function api(pool: pg.Pool, desk: Desk, ai: boolean) {
  const view = async () => {
    const { shop, rows, sent, log } = await desk.view();
    const pieces = shop.pieces.map((p) => ({
      ...p, here: Math.max(0, shop.onHand[p.sku] ?? 0), elsewhere: shop.elsewhere[p.sku] ?? 0,
      promised: shop.offers.filter((o) => o.sku === p.sku && (o.status === "HELD" || o.status === "YES")).length,
      onTheWay: shop.offers.filter((o) => o.sku === p.sku && onTheWay(shop, o)).length,
    }));
    return {
      now: shop.now.toISOString(), store: shop.store, otherStore: shop.otherStore, order: shop.order, ai, pieces, log,
      rows: rows.map((r) => ({
        ...r, arrives: r.arrives?.toISOString() ?? null, client: shop.clients.find((c) => c.id === r.clientId), piece: pieces.find((p) => p.sku === r.sku), lastText: sent.get(r.clientId) ?? null,
      })),
    };
  };
  const done = async (outcome: Promise<Outcome>) => ({ ...(await outcome), desk: view });
  const plain = async <T>(work: Promise<T>) => work.catch((e: unknown) => { throw e instanceof Refusal ? new GraphQLError(e.message) : e; });

  return createYoga({
    graphiql: false,
    landingPage: false,
    schema: createSchema({
      typeDefs,
      resolvers: {
        Query: {
          desk: view,
          draft: (_: unknown, a: { clientId: number; sku: string; useAi: boolean }) => plain(desk.draft(a.clientId, a.sku, a.useAi)),
          check: (_: unknown, a: { clientId: number; sku: string; text: string }) => plain(desk.check(a.clientId, a.sku, a.text)),
        },
        Mutation: {
          send: (_: unknown, a: { clientId: number; sku: string; text: string }) => done(desk.send(a.clientId, a.sku, a.text)),
          moveFromOtherStore: (_: unknown, a: { offerId: number }) => done(desk.move(a.offerId)),
          clientReplies: (_: unknown, a: { offerId: number; answer: "YES" | "NO" | "STOP" }) => done(desk.reply(a.offerId, a.answer)),
          reportStock: (_: unknown, a: { sourceId: string; sku: string; change: number }) => done(desk.reportStock(a.sourceId, a.sku, a.change)),
          nextDay: () => done(desk.nextDay()),
          setOrder: (_: unknown, a: { order: Order }) => done(desk.setOrder(a.order)),
          addRequest: (_: unknown, a: { name: string; sku: string; askedOn: string; textsOk: boolean; spend: number }) => done(desk.addRequest(a)),
          resetSampleData: () => done(reset(pool).then(() => ({ ok: true, message: "The sample data is back.", flags: [] }))),
        },
      },
    }),
  });
}
