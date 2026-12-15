export const SDL = `
type Reason { code: String!, text: String! }
type Patient {
  id: ID!, name: String!, age: Int!, sex: String!, reasons: [Reason!]!
  consentedAt: String, consentedBy: String, orderId: ID
}
type Lab { code: ID!, name: String!, panel: String!, turnaroundDays: Int!, priceCents: Int! }
type OrderEvent { at: String!, from: String, to: String!, note: String! }
type Order {
  id: ID!, patientId: ID!, patientName: String!, labCode: String!, status: String!, idempotencyKey: String!
  labRef: String, attempts: Int!, lastError: String, outboxStatus: String!, createdAt: String!, ageDays: Int!
  events: [OrderEvent!]!
}
type PlacedOrder { order: Order!, replayed: Boolean! }
type LabResult {
  id: ID!, externalId: String!, labCode: String!, labRef: String!, orderId: ID, matched: Boolean!
  receivedAt: String!, summary: String!, patientHint: String, suggestedOrderId: ID
}
type WebhookLogRow { id: ID!, at: String!, labCode: String!, externalId: String, httpStatus: Int!, outcome: String! }
type EhrReport { id: ID!, patientId: ID!, patientName: String!, orderId: ID!, resultId: ID!, deliveredAt: String!, report: String! }
type Reconciliation { staleDays: Int!, staleOrders: [Order!]!, orphanResults: [LabResult!]! }
type SimResult { httpStatus: Int!, outcome: String!, resultId: ID, duplicate: Boolean!, matched: Boolean! }
type Session { sid: String!, labFailNext: Int! }
enum WebhookKind { RESULT DUPLICATE UNKNOWN_ORDER BAD_SIGNATURE }

type Query {
  patients(consentedOnly: Boolean): [Patient!]!
  patient(id: ID!): Patient!
  labs: [Lab!]!
  orders(status: String): [Order!]!
  order(id: ID!): Order!
  results: [LabResult!]!
  webhookLog: [WebhookLogRow!]!
  ehrReports(patientId: ID): [EhrReport!]!
  reconciliation(days: Int): Reconciliation!
  session: Session!
}

type Mutation {
  recordConsent(patientId: ID!, educationViewed: Boolean!, signedBy: String!): Patient!
  placeOrder(patientId: ID!, labCode: String!, idempotencyKey: String!): PlacedOrder!
  retryOrder(orderId: ID!): Order!
  armLabFault(count: Int!): Session!
  simulateLabWebhook(kind: WebhookKind!, orderId: ID): SimResult!
  repairOrphan(resultId: ID!, orderId: ID!): LabResult!
  repairStale(orderId: ID!): Order!
  resetSession: Session!
}
`;
