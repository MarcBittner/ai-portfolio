"""The partner GraphQL API: cost limit before execution, scope check on every field."""

from __future__ import annotations

from graphql import (
    GraphQLError,
    TypeInfo,
    TypeInfoVisitor,
    Visitor,
    build_schema,
    get_named_type,
    get_nullable_type,
    graphql_sync,
    is_list_type,
    parse,
    validate,
    visit,
)
from graphql.language import ast

SDL = """
type Query {
  business: Business!
  appointments(first: Int = 5): [Appointment!]
  clients(first: Int = 5): [Client!]
  sales(first: Int = 7): [Sale!]
  staff: [Staff!]
}
type Mutation { cancelAppointment(id: ID!): Appointment }
type Business { name: String! }
type Appointment { id: ID!, startsAt: String!, service: String!, status: String!, client: Client, staff: Staff }
type Client { id: ID!, firstName: String!, email: String, phone: String, appointments(first: Int = 5): [Appointment!] }
type Staff { id: ID!, name: String!, role: String! }
type Sale { day: String!, total: Int! }
"""
SCHEMA = build_schema(SDL)
MAX_COST = 200
MAX_FIRST = 50
MAX_QUERY = 4000

FIELD_SCOPES = {
    ("Query", "appointments"): "appointments:read",
    ("Query", "clients"): "clients:read",
    ("Query", "sales"): "sales:read",
    ("Query", "staff"): "staff:read",
    ("Mutation", "cancelAppointment"): "appointments:write",
    ("Appointment", "client"): "clients:read",
    ("Appointment", "staff"): "staff:read",
    ("Client", "email"): "clients.contact:read",
    ("Client", "phone"): "clients.contact:read",
    ("Client", "appointments"): "appointments:read",
}


def needed_scopes(query: str) -> list[str]:
    doc = parse(query)
    info = TypeInfo(SCHEMA)
    found: set[str] = set()

    class Collect(Visitor):
        def enter_field(self, node, *_):
            parent = info.get_parent_type()
            if parent and (scope := FIELD_SCOPES.get((parent.name, node.name.value))):
                found.add(scope)

    visit(doc, TypeInfoVisitor(info, Collect()))
    return sorted(found)


def cost(query: str, variables: dict | None = None) -> int:
    """Worst-case number of fields resolved: a list multiplies everything under it."""
    doc = parse(query)
    fragments = {d.name.value: d for d in doc.definitions if isinstance(d, ast.FragmentDefinitionNode)}

    def size(node, field) -> int:
        for a in node.arguments:
            if a.name.value == "first":
                if isinstance(a.value, ast.IntValueNode):
                    return max(0, min(int(a.value.value), MAX_FIRST))
                return MAX_FIRST
        default = field.args["first"].default_value if "first" in field.args else 10
        return int(default)

    def walk(selections, parent, seen) -> int:
        total = 0
        for s in selections.selections:
            if isinstance(s, ast.FieldNode):
                field = getattr(parent, "fields", {}).get(s.name.value)
                if field is None:
                    continue
                child = 0
                if s.selection_set:
                    child = walk(s.selection_set, get_named_type(field.type), seen)
                n = size(s, field) if is_list_type(get_nullable_type(field.type)) else 1
                total += 1 + n * child
            elif isinstance(s, ast.InlineFragmentNode):
                t = SCHEMA.get_type(s.type_condition.name.value) if s.type_condition else parent
                total += walk(s.selection_set, t, seen)
            else:
                name = s.name.value
                if name in fragments and name not in seen:
                    frag = fragments[name]
                    t = SCHEMA.get_type(frag.type_condition.name.value)
                    total += walk(frag.selection_set, t, seen | {name})
        return total

    total = 0
    for d in doc.definitions:
        if isinstance(d, ast.OperationDefinitionNode):
            root = SCHEMA.mutation_type if d.operation.value == "mutation" else SCHEMA.query_type
            total += walk(d.selection_set, root, frozenset())
    return total


def _resolve(business: dict, parent: str, field: str, source, args: dict):
    def first(rows):
        return rows[: max(0, min(args.get("first") or 0, MAX_FIRST))]

    def by_id(table, key):
        return next((r for r in business[table] if r["id"] == key), None)

    if parent == "Query":
        if field == "business":
            return business
        if field == "staff":
            return business["staff"]
        return first(business[field])
    if parent == "Mutation":
        row = by_id("appointments", args["id"])
        if row is None:
            raise GraphQLError("appointment not found for this business", extensions={"code": "NOT_FOUND"})
        row["status"] = "cancelled"
        return row
    if parent == "Appointment" and field == "client":
        return by_id("clients", source["client_id"])
    if parent == "Appointment" and field == "staff":
        return by_id("staff", source["staff_id"])
    if parent == "Client" and field == "appointments":
        return first([a for a in business["appointments"] if a["client_id"] == source["id"]])
    return source[field]


def execute(query: str, business: dict, granted: set[str]) -> dict:
    """Run one request as an app installed in one business. Resolvers can only reach that business."""
    if len(query) > MAX_QUERY:
        return _refused("QUERY_TOO_LONG", f"query is over {MAX_QUERY} characters")
    try:
        doc = parse(query)
        errors = validate(SCHEMA, doc)
        if errors:
            return _refused("INVALID", errors[0].message)
        price = cost(query)
    except GraphQLError as e:
        return _refused("INVALID", e.message)
    except RecursionError:
        return _refused("INVALID", "query is nested too deeply")
    if price > MAX_COST:
        return _refused("TOO_EXPENSIVE", f"query cost {price} is over the limit of {MAX_COST}", price)
    denied: set[str] = set()

    def guard(next_, source, info, **args):
        parent, field = info.parent_type.name, info.field_name
        if parent.startswith("__") or field.startswith("__"):
            return next_(source, info, **args)
        scope = FIELD_SCOPES.get((parent, field))
        if scope and scope not in granted:
            denied.add(scope)
            raise GraphQLError(f"missing scope {scope} for {parent}.{field}",
                               extensions={"code": "FORBIDDEN", "scope": scope})
        return _resolve(business, parent, field, source, args)

    result = graphql_sync(SCHEMA, query, middleware=[guard])
    messages = list(dict.fromkeys(e.message for e in result.errors or []))
    return {"data": result.data, "errors": messages, "cost": price, "denied": sorted(denied),
            "status": "forbidden" if denied else "error" if messages else "ok"}


def _refused(code: str, message: str, price: int = 0) -> dict:
    return {"data": None, "errors": [message], "cost": price, "denied": [], "status": code.lower()}
