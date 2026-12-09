import { buildSchema, graphql } from "graphql";
import type { Desk } from "./runtime.ts";

export const schema = buildSchema(`
  type WorkOrder { id: ID!, homeId: String!, text: String!, category: String!, urgency: String!, respondWithin: String!, assignee: String!, status: String!, summary: String!, evidence: String!, reply: String!, source: String!, attempts: Int!, needsApproval: Boolean!, notes: [String!]! }
  type Monitor { name: String!, value: Int!, over: Int!, firing: Boolean!, runbook: String! }
  type Metrics { received: Int!, triaged: Int!, failures: Int!, dlqDepth: Int!, emergencies: Int!, rulesFallbacks: Int! }
  type State { orders: [WorkOrder!]!, monitors: [Monitor!]!, metrics: Metrics!, log: [String!]!, outage: Boolean! }
  type Query { state: State! }
  type Mutation {
    report(id: ID!, homeId: String!, text: String!): State!
    approve(id: ID!): State!
    outage(on: Boolean!): State!
    redrive: State!
  }
`);

const state = (d: Desk) => ({ orders: [...d.orders.values()].reverse(), monitors: d.monitors(), metrics: d.metrics(), log: d.log, outage: d.outage });

export function execute(desk: Desk, query: string, variables?: Record<string, unknown>) {
  return graphql({
    schema,
    source: query,
    variableValues: variables,
    rootValue: {
      state: () => state(desk),
      report: async (a: { id: string; homeId: string; text: string }) => {
        if (desk.orders.size + desk.dlq.length >= 50) throw new Error("demo limit reached: reload the page to start over");
        await desk.receive(a);
        return state(desk);
      },
      approve: (a: { id: string }) => (desk.approve(a.id), state(desk)),
      outage: (a: { on: boolean }) => ((desk.outage = a.on), state(desk)),
      redrive: async () => (await desk.redrive(), state(desk)),
    },
  });
}
