export const typeDefs = `
  type Candidate { partId: ID!, mpn: String!, description: String! }
  type Line { index: Int!, ref: String!, qty: Int!, text: String!, partId: ID, mpn: String, method: String!, note: String!, candidates: [Candidate!]! }
  type Buy { supplier: String!, sku: String!, qty: Int!, price: Float! }
  type Alternate { partId: ID!, mpn: String!, stock: Int!, price: Float!, allowed: Boolean!, reasons: [String!]! }
  type PartPlan {
    partId: ID!, mpn: String!, refs: [String!]!, need: Int!, stock: Int!, short: Int!,
    substituteId: ID, substituteMpn: String, buys: [Buy!]!, flags: [String!]!, alternates: [Alternate!]!
  }
  type Check { vehicles: Int!, ready: Int!, cost: Float!, shortParts: Int!, unmatchedLines: Int!, parts: [PartPlan!]!, lines: [Line!]! }
  type Suggestion { partId: ID, mpn: String, tier: String!, label: String!, accepted: Boolean!, reason: String!, reply: String! }
  type EvalRow { kind: String!, passed: Int!, total: Int!, wrong: Int! }
  type Event { id: Int!, topic: String!, payload: String!, createdAt: String! }
  input Confirmed { line: Int!, partId: ID! }
  input CheckInput { orders: String!, vehicles: Int!, needByDays: Int!, confirmed: [Confirmed!] }
  type Query {
    sampleOrders: String!
    check(session: String!, input: CheckInput!): Check!
    eval: [EvalRow!]!
    events(session: String!): [Event!]!
  }
  type Mutation {
    suggestMatch(session: String!, text: String!): Suggestion!
    approveSubstitute(session: String!, partId: ID!, substituteId: ID!, approvedBy: String!): Boolean!
    reset(session: String!): Boolean!
  }
`;
