from __future__ import annotations

from graphql import GraphQLSchema, build_ast_schema, execute, parse, validate

from . import service

SDL = """
type Query {
  summary: Summary!
  tasks(status: String, propertyId: Int, limit: Int = 50, offset: Int = 0): [Task!]!
  properties: [Property!]!
}
type Mutation {
  updateTaskStatus(id: Int!, status: String!): Task
}
type Summary { properties: Int!, assignees: Int!, open: Int!, inProgress: Int!, done: Int! }
type Property { id: Int!, name: String!, city: String!, bedrooms: Int!, tasks: [Task!]! }
type Assignee { id: Int!, name: String!, kind: String! }
type Task { id: Int!, title: String!, type: String!, status: String!, priority: String!, notes: String!, due: String, property: Property!, assignee: Assignee }
"""


def _due(t, info):
    return t.due.date().isoformat() if t.due else None


def build_schema() -> GraphQLSchema:
    schema = build_ast_schema(parse(SDL))
    q = schema.query_type.fields
    q["summary"].resolve = lambda _r, info: _summary(info)
    q["tasks"].resolve = _tasks
    q["properties"].resolve = lambda _r, info: service.list_properties(info.context["s"], eager=True)
    schema.mutation_type.fields["updateTaskStatus"].resolve = lambda _r, info, id, status: service.update_task(info.context["s"], id, {"status": status})
    schema.type_map["Task"].fields["due"].resolve = _due
    return schema


def _selected(info) -> set[str]:
    names: set[str] = set()
    for node in info.field_nodes:
        if node.selection_set:
            names.update(sel.name.value for sel in node.selection_set.selections if hasattr(sel, "name"))
    return names


def _tasks(_r, info, status=None, propertyId=None, limit=50, offset=0):
    """Joins property and assignee only when the query asks for them, so a narrow query stays a single statement."""
    return service.list_tasks(info.context["s"], status, propertyId, limit, offset, with_relations=bool(_selected(info) & {"property", "assignee"}))


def _summary(info):
    d = service.summary(info.context["s"])
    b = d["by_status"]
    return {"properties": d["properties"], "assignees": d["assignees"], "open": b.get("open", 0), "inProgress": b.get("in_progress", 0), "done": b.get("done", 0)}


def run(schema: GraphQLSchema, session, query: str, variables: dict | None = None) -> dict:
    doc = parse(query)
    errors = validate(schema, doc)
    if errors:
        return {"errors": [{"message": e.message} for e in errors]}
    res = execute(schema, doc, context_value={"s": session}, variable_values=variables)
    out: dict = {}
    if res.data is not None:
        out["data"] = res.data
    if res.errors:
        out["errors"] = [{"message": e.message} for e in res.errors]
    return out
