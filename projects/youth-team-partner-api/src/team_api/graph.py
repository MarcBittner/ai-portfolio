"""The partner GraphQL API: cost limit before execution, scope check on every field, deprecation report."""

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

SUNSET = "2031-06-30"
SDL = f"""
type Query {{
  team: Team!
  games(first: Int = 5): [Game!]
  players(first: Int = 5): [Player!]
  payments(first: Int = 7): [Payment!]
  coaches: [Coach!]
}}
type Mutation {{ postponeGame(id: ID!): Game }}
type Team {{ name: String!, ageGroup: String! }}
type Game {{
  id: ID!
  startsAt: String!
  opponent: String!
  status: String!
  score: String
  location: String @deprecated(reason: "Use venue {{ name address }}. Removed on {SUNSET}.")
  venue: Venue!
  coach: Coach
  lineup(first: Int = 5): [Player!]
}}
type Venue {{ name: String!, address: String! }}
type Player {{ id: ID!, firstName: String!, jersey: Int!, guardianEmail: String, guardianPhone: String, games(first: Int = 5): [Game!] }}
type Coach {{ id: ID!, name: String!, role: String! }}
type Payment {{ day: String!, total: Int! }}
"""
SCHEMA = build_schema(SDL)
MAX_COST = 200
MAX_FIRST = 50
MAX_QUERY = 4000

FIELD_SCOPES = {
    ("Query", "games"): "games:read",
    ("Query", "players"): "roster:read",
    ("Query", "payments"): "payments:read",
    ("Query", "coaches"): "coaches:read",
    ("Mutation", "postponeGame"): "games:write",
    ("Game", "coach"): "coaches:read",
    ("Game", "lineup"): "roster:read",
    ("Player", "guardianEmail"): "guardians.contact:read",
    ("Player", "guardianPhone"): "guardians.contact:read",
    ("Player", "games"): "games:read",
}


def inspect(query: str) -> tuple[list[str], list[dict]]:
    """Scopes the query needs and deprecated fields it touches, aliases and fragments included."""
    doc = parse(query)
    info = TypeInfo(SCHEMA)
    found: set[str] = set()
    old: dict[str, str] = {}

    class Collect(Visitor):
        def enter_field(self, node, *_):
            parent = info.get_parent_type()
            if not parent:
                return
            if scope := FIELD_SCOPES.get((parent.name, node.name.value)):
                found.add(scope)
            field = info.get_field_def()
            if field is not None and field.deprecation_reason:
                old[f"{parent.name}.{node.name.value}"] = field.deprecation_reason

    visit(doc, TypeInfoVisitor(info, Collect()))
    return sorted(found), [{"field": k, "reason": v, "sunset": SUNSET} for k, v in sorted(old.items())]


def needed_scopes(query: str) -> list[str]:
    return inspect(query)[0]


def cost(query: str) -> int:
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


def _resolve(team: dict, parent: str, field: str, source, args: dict):
    def first(rows):
        return rows[: max(0, min(args.get("first") or 0, MAX_FIRST))]

    if parent == "Query":
        if field == "team":
            return team
        if field == "coaches":
            return team["coaches"]
        return first(team[field])
    if parent == "Mutation":
        row = next((g for g in team["games"] if g["id"] == args["id"]), None)
        if row is None:
            raise GraphQLError("game not found for this team", extensions={"code": "NOT_FOUND"})
        row["status"] = "postponed"
        return row
    if parent == "Game" and field == "coach":
        return next((c for c in team["coaches"] if c["id"] == source["coach_id"]), None)
    if parent == "Game" and field == "lineup":
        return first(team["players"])
    if parent == "Game" and field == "location":
        return source["venue"]["name"]
    if parent == "Player" and field == "games":
        return first(team["games"])
    return source[field]


def execute(query: str, team: dict, granted: set[str]) -> dict:
    """Run one request as an app installed on one team. Resolvers can only reach that team."""
    if len(query) > MAX_QUERY:
        return _refused("QUERY_TOO_LONG", f"query is over {MAX_QUERY} characters")
    try:
        doc = parse(query)
        errors = validate(SCHEMA, doc)
        if errors:
            return _refused("INVALID", errors[0].message)
        price = cost(query)
        _, deprecated = inspect(query)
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
        return _resolve(team, parent, field, source, args)

    result = graphql_sync(SCHEMA, query, middleware=[guard])
    messages = list(dict.fromkeys(e.message for e in result.errors or []))
    return {"data": result.data, "errors": messages, "cost": price, "denied": sorted(denied),
            "deprecated": deprecated,
            "status": "forbidden" if denied else "error" if messages else "ok"}


def _refused(code: str, message: str, price: int = 0) -> dict:
    return {"data": None, "errors": [message], "cost": price, "denied": [], "deprecated": [],
            "status": code.lower()}
