"""GraphQL schema and resolvers. The SDL below is also the contract the checker compares against."""
from graphql import GraphQLSchema, build_schema, graphql_sync

from rolloutconsole import assistant, flags, guard

SDL = '''
type Query {
  viewer(userId: String!): Viewer!
  flag: Flag!
  audit(limit: Int = 10): [AuditEntry!]!
}
type Mutation {
  setRollout(percent: Int!, actor: String!): Flag!
  killSwitch(on: Boolean!, actor: String!): Flag!
  injectDelay(ms: Int!, actor: String!): Flag!
  ask(userId: String!, question: String!): Answer!
}
type Viewer { userId: String!  bucket: Int!  assistantEnabled: Boolean!  reason: String! }
type Flag { name: String!  percent: Int!  killed: Boolean!  halted: Boolean!  haltReason: String!  budgetMs: Int!  p95Ms: Float!  samples: Int!  injectMs: Int! }
type AuditEntry { at: String!  actor: String!  action: String!  detail: String! }
type Answer { text: String!  source: String!  tier: String!  note: String!  redactions: [String!]!  sent: String!  latencyMs: Float! }
'''


class Ctx:
    def __init__(self, visitor: str = "local") -> None:
        self.visitor = visitor


def _viewer(_, info, userId):  # noqa: N803
    ev = flags.store.evaluate(userId)
    return {"userId": userId, "bucket": ev["bucket"], "assistantEnabled": ev["enabled"], "reason": ev["reason"]}


def _flag(_, info):
    return flags.store.snapshot()


def _audit(_, info, limit=10):
    return list(reversed(flags.store.audit))[: max(1, min(limit, 50))]


def _set_rollout(_, info, percent, actor):
    flags.store.set_percent(percent, actor[:40])
    return flags.store.snapshot()


def _kill(_, info, on, actor):
    flags.store.kill(on, actor[:40])
    return flags.store.snapshot()


def _inject(_, info, ms, actor):
    flags.store.set_inject(ms, actor[:40])
    return flags.store.snapshot()


def _ask(_, info, userId, question):  # noqa: N803
    visitor = info.context.visitor
    if not guard.limiter.allow(visitor):
        raise PermissionError("rate limited: 20 questions per minute per visitor")
    ev = flags.store.evaluate(userId)
    if not ev["enabled"]:
        raise PermissionError(f"assistant is off for this user: {ev['reason']}")
    out = assistant.ask(question, visitor, flags.store.inject_ms)
    flags.store.record_latency(out["latencyMs"])
    return out


def build() -> GraphQLSchema:
    schema = build_schema(SDL)
    for typ, fields in {
        "Query": {"viewer": _viewer, "flag": _flag, "audit": _audit},
        "Mutation": {"setRollout": _set_rollout, "killSwitch": _kill, "injectDelay": _inject, "ask": _ask},
    }.items():
        for name, fn in fields.items():
            schema.type_map[typ].fields[name].resolve = fn
    return schema


schema = build()


def run(query: str, variables: dict | None, visitor: str) -> dict:
    res = graphql_sync(schema, query, variable_values=variables, context_value=Ctx(visitor))
    out: dict = {"data": res.data}
    if res.errors:
        out["errors"] = [{"message": e.message} for e in res.errors]
    return out
