import { buildSchema, graphql } from "graphql";
import { records, submitCall } from "./service";
import { simulate } from "./sim";
import { Ask } from "./types";

const schema = buildSchema(`
  type Extraction { service: String when: String place: String dest: String needs: [String!]! emergency: Boolean! }
  type Attempt { provider: String! ok: Boolean! atMin: Int! skipped: String }
  type Question { field: String! text: String! }
  type Call { callId: ID! status: String! extraction: Extraction! questions: [Question!]! provider: String attempts: [Attempt!]! escalation: String }
  type Reliability { policy: String! total: Int! assigned: Int! escalated: Int! reliability: Float! p95AssignMin: Int! }
  type Query { calls: [Call!]! call(id: ID!): Call reliability(policy: String = "failover"): Reliability! }
  type Mutation { submitCall(callId: ID!, transcript: String!, down: [String!]): Call! }
`);

const toCall = (r: Awaited<ReturnType<typeof submitCall>>) => ({
  callId: r.callId, status: r.status, extraction: r.extraction, questions: r.questions,
  provider: r.dispatch?.provider ?? null, attempts: r.dispatch?.attempts ?? [], escalation: r.escalation ?? null,
});

export function runGraphql(query: string, variables: Record<string, unknown> | undefined, ai?: Ask) {
  const root = {
    calls: () => records().map(toCall),
    call: ({ id }: { id: string }) => { const r = records().find((x) => x.callId === id); return r ? toCall(r) : null; },
    reliability: ({ policy }: { policy: string }) => simulate(policy === "single" ? "single" : "failover"),
    submitCall: async (a: { callId: string; transcript: string; down?: string[] }) => toCall(await submitCall(a.callId, a.transcript.slice(0, 1200), a.down ?? [], ai)),
  };
  return graphql({ schema, source: query, rootValue: root, variableValues: variables });
}
