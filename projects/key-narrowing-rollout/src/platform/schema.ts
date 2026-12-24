/** The platform API. Every field says who may use it: @needs names the action, @open says why none is needed. */
export const typeDefs = /* GraphQL */ `
enum Level { GRAPH ENVIRONMENT PART ANY }

"The action this field needs. The arguments name where the resource comes from; what is missing comes from the parent path."
directive @needs(action: String!, graph: String, environment: String, part: String) on FIELD_DEFINITION
"No permission needed beyond a valid key of this organisation."
directive @open(why: String!) on FIELD_DEFINITION
"Where the object below this field is. 'each' means: a list that is known only while reading."
directive @at(graph: String, environment: String, part: String, ref: String, each: Level) on FIELD_DEFINITION

type Query {
  graph(id: ID!): Graph @open(why: "names only") @at(graph: "id")
  graphs: [Graph!] @open(why: "names only") @at(each: GRAPH)
  node(ref: String!): Readable @open(why: "the real type has the rule") @at(ref: "ref")
  find(text: String!): [Found!] @open(why: "names only") @at(each: ANY)
  auditLog(first: Int = 20): [AuditEntry!] @needs(action: "audit.export")
}

"Anything with a text a person can read. The rule is on the real type, never here."
interface Readable { ref: ID! document: String }
union Found = Part | UsageReport

type Graph {
  id: ID! @open(why: "names only")
  environments: [Environment!] @open(why: "names only") @at(each: ENVIRONMENT)
  environment(name: String! = "staging"): Environment @open(why: "names only") @at(environment: "name")
}

type Environment {
  name: String! @open(why: "names only")
  graph: Graph @open(why: "names only") @at
  parts: [Part!] @open(why: "names only") @at(each: PART)
  part(name: String!): Part @open(why: "names only") @at(part: "name")
  usage: UsageReport @open(why: "the fields below have the rule") @at
}

type Part implements Readable {
  ref: ID! @open(why: "names only")
  name: String! @open(why: "names only")
  version: Int! @open(why: "a number, no content")
  environment: Environment @open(why: "names only") @at
  schema: String @needs(action: "schema.read")
  document: String @needs(action: "schema.read")
}

type UsageReport implements Readable {
  ref: ID! @open(why: "names only")
  requests: Int @needs(action: "usage.read")
  document: String @needs(action: "usage.read")
}

type AuditEntry {
  at: String! @open(why: "auditLog has the rule")
  action: String! @open(why: "auditLog has the rule")
  resource: String! @open(why: "auditLog has the rule")
  actor: String! @open(why: "auditLog has the rule")
}

input PartInput { part: String!, schema: String! }

type Mutation {
  checkPart(graph: ID!, environment: String! = "staging", part: String!, schema: String!): CheckResult
    @needs(action: "schema.check", graph: "graph", environment: "environment", part: "part")
  publishPart(graph: ID!, environment: String! = "staging", part: String!, schema: String!): PublishResult
    @needs(action: "schema.publish", graph: "graph", environment: "environment", part: "part")
  publishParts(graph: ID!, environments: [String!]!, parts: [PartInput!]!): [PublishResult!]
    @needs(action: "schema.publish", graph: "graph", environment: "environments", part: "parts.part")
  createEnvironment(graph: ID!, name: String!): EnvironmentResult
    @needs(action: "environment.create", graph: "graph", environment: "name")
  deleteEnvironment(graph: ID!, name: String!): DeleteResult
    @needs(action: "environment.delete", graph: "graph", environment: "name")
  reportUsage(graph: ID!, environment: String!, requests: Int!): ReportResult
    @needs(action: "usage.report", graph: "graph", environment: "environment")
  changeRouting(graph: ID!, environment: String!, url: String!): EnvironmentResult
    @needs(action: "routing.write", graph: "graph", environment: "environment")
  inviteMember(email: String!): InviteResult @needs(action: "member.invite")
  createKey(name: String!): KeyResult @needs(action: "key.create")
  revokeKey(id: ID!): KeyResult @needs(action: "key.revoke")
}

type CheckResult { ok: Boolean! @open(why: "result") problem: String @open(why: "result") }
type PublishResult { version: Int! @open(why: "result") part: Part @open(why: "names only") @at }
type EnvironmentResult { environment: Environment @open(why: "names only") @at }
type DeleteResult { deleted: Boolean! @open(why: "result") }
type ReportResult { accepted: Boolean! @open(why: "result") }
type InviteResult { email: String! @open(why: "result") }
type KeyResult { id: ID! @open(why: "result") }
`;
