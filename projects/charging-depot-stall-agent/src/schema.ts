import { buildSchema } from "graphql";
import type { Chat } from "./agent.ts";
import { runEval } from "./eval.ts";
import { depotFor, resetDepot } from "./state.ts";

export const schema = buildSchema(`
  type Session { vehicle: String!, soc: Float!, targetSoc: Float!, requiredSoc: Float!, departureMin: Int!, priority: Boolean! }
  type Charger { id: String!, maxKw: Int!, status: String!, powerKw: Float!, commsLost: Boolean!, errorCode: String!, heartbeatMin: Int!, session: Session }
  type Site { id: String!, name: String!, region: String!, capKw: Int!, drawKw: Int!, chargers: [Charger!]! }
  type Alert { id: String!, chargerId: String!, site: String!, kind: String!, reason: String! }
  type Proposal { alertId: String!, action: String!, target: String!, note: String!, source: String!, tier: String!, label: String!, rejected: String, ocpp: [String!]! }
  type AuditEntry { atMin: Int!, alertId: String!, decision: String!, action: String!, source: String!, ocpp: [String!]! }
  type DetectorRow { label: String!, tp: Int!, fp: Int!, fn: Int!, precision: Float!, recall: Float! }
  type GateRow { name: String!, accept: Boolean!, got: Boolean!, reason: String! }
  type EvalReport { detector: [DetectorRow!]!, gate: [GateRow!]!, misses: [String!]!, pass: Boolean! }
  type Query { clock: Int!, sites: [Site!]!, alerts: [Alert!]!, proposals: [Proposal!]!, audit: [AuditEntry!]!, evalReport: EvalReport! }
  type Mutation { tick(minutes: Int!): Int!, propose(alertId: String!): Proposal!, decide(alertId: String!, approve: Boolean!): AuditEntry!, reset: Int! }
`);

export function rootFor(visitor: string, chat: Chat) {
  const d = depotFor(visitor);
  return {
    clock: () => d.clock,
    sites: () => d.sites(),
    alerts: () => d.alerts(),
    proposals: () => [...d.proposals.values()],
    audit: () => d.audit,
    evalReport: () => runEval(),
    tick: ({ minutes }: { minutes: number }) => d.tick(minutes),
    propose: ({ alertId }: { alertId: string }) => d.propose(alertId, chat, visitor),
    decide: ({ alertId, approve }: { alertId: string; approve: boolean }) => d.decide(alertId, approve),
    reset: () => resetDepot(visitor).clock,
  };
}
