import { buildSchema, graphql } from "graphql";
import { effectsFor, Tenant } from "./engine";
import { ruleLine } from "./rules";
import { Order } from "./types";

export const SDL = `
type Effect { rule: Int! action: String! detail: String! }
type Order {
  id: ID! customer: String! channel: String! country: String! total: Float!
  status: String! overdueDays: Int! effects: [Effect!]!
}
type RuleOut { index: Int! line: String! source: String! evidence: String! }
type Query {
  orders(channel: String, status: String, hasEffects: Boolean): [Order!]!
  order(id: ID!): Order
  rules: [RuleOut!]!
}
type Mutation { decideHold(orderId: ID!, approve: Boolean!): Order }
`;

const schema = buildSchema(SDL);

const view = (t: Tenant) => (o: Order) => ({ ...o, status: t.status(o), effects: effectsFor(o, t.rules) });

const root = (t: Tenant) => ({
  orders: (a: { channel?: string; status?: string; hasEffects?: boolean }) =>
    t.orders.map(view(t)).filter((o) =>
      (!a.channel || o.channel === a.channel) && (!a.status || o.status === a.status) &&
      (a.hasEffects === undefined || (o.effects.length > 0) === a.hasEffects)),
  order: (a: { id: string }) => { const o = t.orders.find((x) => x.id === a.id); return o ? view(t)(o) : null; },
  rules: () => t.rules.map((r, index) => ({ index, line: ruleLine(r), source: r.source, evidence: r.evidence })),
  decideHold: (a: { orderId: string; approve: boolean }) => {
    const o = t.orders.find((x) => x.id === a.orderId);
    if (!o) throw new Error("no such order");
    if (t.status(o) !== "on hold") throw new Error("order is not on hold");
    t.decisions.set(o.id, a.approve);
    return view(t)(o);
  },
});

export async function run(t: Tenant, query: string, variables?: Record<string, unknown>) {
  if (query.length > 4000) throw new Error("query too large");
  return graphql({ schema, source: query, rootValue: root(t), variableValues: variables });
}

export const SAMPLE_QUERY = `{
  orders(hasEffects: true) {
    id customer channel total status
    effects { action detail }
  }
}`;
