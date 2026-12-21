export const SDL = `
enum Lane { PLATFORM TENANT }
type Tenant { id: ID!, name: String!, wave: Int!, waveName: String!, errorRatePct: Float!, healthy: Boolean!, roles: [String!]! }
type TenantPhase { tenantId: ID!, tenantName: String!, wave: Int!, done: Int!, state: String! }
type Migration {
  id: ID!, title: String!, sql: [String!]!, tenants: [TenantPhase!]!, nextPhase: [WaveNext!]!, log: [String!]!, finished: Boolean!
}
type WaveNext { wave: Int!, waveName: String!, phase: String }
type Rule { id: ID!, severity: String!, message: String!, when: String!, require: [String!]! }
type Doc { id: ID!, kind: String!, title: String!, summary: String!, agentContext: String!, rules: [Rule!]! }
type Module { id: ID!, name: String!, ownerLane: Lane!, skillId: String! }
type Finding { ruleId: String!, severity: String!, message: String!, docId: String! }
type Verdict { verdict: String!, findings: [Finding!]!, moduleOwner: Lane!, skillId: String! }
type Caller { lane: Lane!, tenant: String, allowedTenants: [String!]! }
input ChangeInput {
  title: String!, moduleId: ID!, lane: Lane!, touchesPermissions: Boolean!
  migrationKind: String, rfcId: String, runbookId: String, skillUpdated: Boolean!
}
type Query {
  caller: Caller!
  tenants: [Tenant!]!
  migrations: [Migration!]!
  docs(kind: String): [Doc!]!
  modules: [Module!]!
}
type Mutation {
  advanceWave(migrationId: ID!, wave: Int!): Migration!
  rollbackTenant(migrationId: ID!, tenantId: ID!): Migration!
  runRunbook(runbookId: ID!, tenantId: ID!): Tenant!
  checkChange(input: ChangeInput!): Verdict!
  resetSession: Boolean!
}
`;
