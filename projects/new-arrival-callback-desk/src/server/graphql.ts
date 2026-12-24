import { createSchema, createYoga } from "graphql-yoga";
import { GraphQLError } from "graphql";
import { DESK_ID, type Desks } from "./desks";
import { Refusal, type Desk, type Outcome } from "./desk";
import { onTheWay, type Order } from "./turns";

const typeDefs = /* GraphQL */ `
  enum Group { BROKEN UPDATE NOW HELD WAITS NOT_NOW }
  enum Order { ASKED_FIRST BUYS_MOST }
  enum Answer { YES NO STOP BOUGHT }
  type Piece { sku: ID! name: String! size: String! priceCents: Int! here: Int! promised: Int! onTheWay: Int! elsewhere: Int! }
  type Client { id: Int! name: String! spendCents: Int! }
  type Row { client: Client! piece: Piece! group: Group! reason: String! offerId: Int arrives: String lastText: String }
  type Desk { now: String! store: String! otherStore: String! order: Order! ai: Boolean! pieces: [Piece!]! rows: [Row!]! log: [String!]! result: Result! }
  type Result { offers: Int! bought: Int! boughtCents: Int! }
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

type Ctx = { request: Request };

export function api(desks: Desks, ai: boolean) {
  const view = async (desk: Desk) => {
    const { shop, rows, sent, log, result } = await desk.view();
    const pieces = shop.pieces.map((p) => ({
      ...p, here: Math.max(0, shop.onHand[p.sku] ?? 0), elsewhere: shop.elsewhere[p.sku] ?? 0,
      promised: shop.offers.filter((o) => o.sku === p.sku && (o.status === "HELD" || o.status === "YES")).length,
      onTheWay: shop.offers.filter((o) => o.sku === p.sku && onTheWay(shop, o)).length,
    }));
    return {
      now: shop.now.toISOString(), store: shop.store, otherStore: shop.otherStore, order: shop.order, ai, pieces, log, result,
      rows: rows.map((r) => ({
        ...r, arrives: r.arrives?.toISOString() ?? null, client: shop.clients.find((c) => c.id === r.clientId), piece: pieces.find((p) => p.sku === r.sku), lastText: sent.get(r.clientId) ?? null,
      })),
    };
  };
  const mine = (context: Ctx) => {
    const id = context.request.headers.get("x-desk") ?? "";
    if (!DESK_ID.test(id)) throw new GraphQLError("The page did not say which desk it shows. Reload the page.");
    return desks.of(id);
  };
  /** A change meant for a desk that is gone, after a restart or a long pause, is not made on a new one. */
  const done = async (context: Ctx, work: (desk: Desk) => Promise<Outcome>) => {
    const { desk, fresh } = await mine(context);
    const outcome = fresh ? { ok: false, message: "Nothing was changed. This desk was cleared after a restart or a long pause. Here is a fresh one.", flags: [] } : await work(desk);
    return { ...outcome, desk: () => view(desk) };
  };
  const plain = async <T>(work: Promise<T>) => work.catch((e: unknown) => { throw e instanceof Refusal ? new GraphQLError(e.message) : e; });

  return createYoga({
    graphiql: false,
    landingPage: false,
    maskedErrors: { errorMessage: "The desk could not do that. Try again." },
    schema: createSchema({
      typeDefs,
      resolvers: {
        Query: {
          desk: async (_: unknown, __: unknown, c: Ctx) => view((await mine(c)).desk),
          draft: (_: unknown, a: { clientId: number; sku: string; useAi: boolean }, c: Ctx) => plain(mine(c).then(({ desk }) => desk.draft(a.clientId, a.sku, a.useAi))),
          check: (_: unknown, a: { clientId: number; sku: string; text: string }, c: Ctx) => plain(mine(c).then(({ desk }) => desk.check(a.clientId, a.sku, a.text))),
        },
        Mutation: {
          send: (_: unknown, a: { clientId: number; sku: string; text: string }, c: Ctx) => done(c, (desk) => desk.send(a.clientId, a.sku, a.text)),
          moveFromOtherStore: (_: unknown, a: { offerId: number }, c: Ctx) => done(c, (desk) => desk.move(a.offerId)),
          clientReplies: (_: unknown, a: { offerId: number; answer: "YES" | "NO" | "STOP" | "BOUGHT" }, c: Ctx) => done(c, (desk) => desk.reply(a.offerId, a.answer)),
          reportStock: (_: unknown, a: { sourceId: string; sku: string; change: number }, c: Ctx) => done(c, (desk) => desk.reportStock(a.sourceId, a.sku, a.change)),
          nextDay: (_: unknown, __: unknown, c: Ctx) => done(c, (desk) => desk.nextDay()),
          setOrder: (_: unknown, a: { order: Order }, c: Ctx) => done(c, (desk) => desk.setOrder(a.order)),
          addRequest: (_: unknown, a: { name: string; sku: string; askedOn: string; textsOk: boolean; spend: number }, c: Ctx) => done(c, (desk) => desk.addRequest(a)),
          resetSampleData: async (_: unknown, __: unknown, c: Ctx) => {
            const { desk } = await mine(c);
            return { ...(await desk.reset()), desk: () => view(desk) };
          },
        },
      },
    }),
  });
}
