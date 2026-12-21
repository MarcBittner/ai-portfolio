"""GraphQL aggregation layer: one schema, many upstream services.

Non-critical upstream failures degrade fields to null and are reported in extensions.degraded; critical failures fail the request. Mutations fail closed.
"""
from __future__ import annotations

import copy
import itertools
import threading

from graphql import GraphQLError, build_schema

from . import builder
from .flags import Flags
from .upstream import CATALOG, ORDERS, PRO_ACCOUNTS, UpstreamError, build_upstreams
from .upstream import LISTS as SEED_LISTS

SDL = """
type Query {
  returnsDesk(orderId: ID!): ReturnsDesk
  lists(userId: ID!): [ShoppingList!]!
  proDashboard(accountId: ID!): ProDashboard
}
type Mutation {
  startReturn(orderId: ID!, lineId: ID!, reason: String!): ReturnTicket!
  modifyOrder(orderId: ID!, lineId: ID!, quantity: Int!): ModifyResult!
  buildList(userId: ID!, prompt: String!): BuiltList!
}
type ReturnsDesk { orderId: ID! status: String! placedDaysAgo: Int! lines: [DeskLine!]! }
type DeskLine { id: ID! sku: String! name: String! quantity: Int! unitPrice: Float! returnable: Boolean returnNote: String inStock: Int }
type ReturnTicket { ticketId: ID! orderId: ID! lineId: ID! status: String! }
type ModifyResult { orderId: ID! lineId: ID! quantity: Int! inStock: Int! }
type ListItem { sku: String! name: String! quantity: Int! unitPrice: Float! }
type ShoppingList { id: ID! name: String! items: [ListItem!]! total: Float! }
type BuiltList { id: ID! name: String! source: String! items: [ListItem!]! total: Float! }
type ProDashboard { company: String! tier: String! creditLimit: Float creditAvailable: Float openQuotes: Int recentOrders: [ProOrder!] }
type ProOrder { id: ID! total: Float! }
"""

schema = build_schema(SDL)


def client_error(msg: str) -> GraphQLError:
    return GraphQLError(msg, extensions={"code": "BAD_REQUEST"})


class Store:
    def __init__(self, caller=builder.call_gateway):
        self.upstreams = build_upstreams()
        self.flags = Flags()
        self.lists = copy.deepcopy(SEED_LISTS)
        self.orders = copy.deepcopy(ORDERS)
        self.tickets = itertools.count(5001)
        self.list_ids = itertools.count(10)
        self.caller = caller
        self.lock = threading.Lock()

    def reset(self):
        self.__init__(self.caller)


class Ctx:
    def __init__(self, store: Store, user: str = "anonymous"):
        self.store = store
        self.user = user
        self.degraded: list[str] = []
        self.latencies: list[int] = []
        self.server_error = False

    def fetch(self, name: str, fn):
        up = self.store.upstreams[name]
        try:
            value, ms = up.call(fn)
        except UpstreamError as e:
            self.degraded.append(f"{e.service}: {e.kind}")
            if up.critical:
                self.server_error = True
                raise GraphQLError(f"{e.service} unavailable ({e.kind})", extensions={"code": "UPSTREAM_UNAVAILABLE"}) from e
            return None
        self.latencies.append(ms)
        return value

    def fail_closed(self, name: str, fn):
        up = self.store.upstreams[name]
        try:
            value, ms = up.call(fn)
        except UpstreamError as e:
            self.degraded.append(f"{e.service}: {e.kind}")
            self.server_error = True
            raise GraphQLError(f"{e.service} unavailable ({e.kind}); change not applied", extensions={"code": "UPSTREAM_UNAVAILABLE"}) from e
        self.latencies.append(ms)
        return value

    def total_ms(self) -> int:
        return 12 + (max(self.latencies) if self.latencies else 0)


def order_of(ctx: Ctx, order_id: str) -> dict:
    o = ctx.fetch("orders", lambda: ctx.store.orders.get(order_id))
    if o is None:
        raise client_error(f"no order {order_id}")
    return o


def item_rows(ctx: Ctx, pairs) -> list[dict]:
    cat = ctx.fetch("catalog", lambda: CATALOG)
    return [{"sku": s, "name": cat[s][0], "quantity": q, "unitPrice": cat[s][1]} for s, q in pairs]


def with_total(row: dict) -> dict:
    return {**row, "total": round(sum(i["quantity"] * i["unitPrice"] for i in row["items"]), 2)}


def returns_desk(_root, info, orderId):
    ctx: Ctx = info.context
    o = order_of(ctx, orderId)
    cat = ctx.fetch("catalog", lambda: CATALOG)
    policy = ctx.fetch("returns-policy", lambda: True)
    stock = ctx.fetch("inventory", lambda: {s: v[2] for s, v in CATALOG.items()})
    lines = []
    for lid, sku, qty in o["lines"]:
        line = {"id": lid, "sku": sku, "name": cat[sku][0], "quantity": qty, "unitPrice": cat[sku][1], "returnable": None, "returnNote": "return policy service unavailable", "inStock": stock[sku] if stock else None}
        if policy:
            ok, note = eligibility(o)
            line["returnable"], line["returnNote"] = ok, note
        lines.append(line)
    return {"orderId": orderId, "status": o["status"], "placedDaysAgo": o["placed_days_ago"], "lines": lines}


def eligibility(o: dict) -> tuple[bool, str]:
    if o["status"] != "delivered":
        return False, "not delivered yet: modify or cancel instead"
    if o["placed_days_ago"] > 30:
        return False, f"outside the 30-day window ({o['placed_days_ago']} days)"
    return True, f"eligible, {30 - o['placed_days_ago']} days left"


def lists(_root, info, userId):
    ctx: Ctx = info.context
    rows = ctx.fetch("lists", lambda: ctx.store.lists.get(userId, []))
    return [with_total({"id": r["id"], "name": r["name"], "items": item_rows(ctx, r["items"])}) for r in rows]


def pro_dashboard(_root, info, accountId):
    ctx: Ctx = info.context
    acct = ctx.fetch("pro-accounts", lambda: PRO_ACCOUNTS.get(accountId))
    if acct is None:
        if not any(d.startswith("pro-accounts") for d in ctx.degraded):
            raise client_error(f"no account {accountId}")
        return None
    out = {"company": acct["company"], "tier": acct["tier"], "creditLimit": None, "creditAvailable": None, "openQuotes": None, "recentOrders": None}
    if ctx.store.flags.enabled("pro_dashboard_v2", accountId):
        out.update(creditLimit=acct["credit_limit"], creditAvailable=round(acct["credit_limit"] - acct["balance"], 2), openQuotes=acct["open_quotes"], recentOrders=[{"id": i, "total": t} for i, t in acct["recent"]])
    return out


def start_return(_root, info, orderId, lineId, reason):
    ctx: Ctx = info.context
    if not ctx.store.flags.enabled("returns_self_serve", ctx.user):
        raise client_error("self-serve returns are not enabled for this customer yet")
    o = order_of(ctx, orderId)
    if not any(lid == lineId for lid, _s, _q in o["lines"]):
        raise client_error(f"no line {lineId}")
    ctx.fail_closed("returns-policy", lambda: True)
    ok, note = eligibility(o)
    if not ok:
        raise client_error(note)
    with ctx.store.lock:
        tid = next(ctx.store.tickets)
    return {"ticketId": f"ret-{tid}", "orderId": orderId, "lineId": lineId, "status": "label emailed"}


def modify_order(_root, info, orderId, lineId, quantity):
    ctx: Ctx = info.context
    if not ctx.store.flags.enabled("modify_order", ctx.user):
        raise client_error("order changes are not enabled for this customer yet")
    o = order_of(ctx, orderId)
    if o["status"] != "processing":
        raise client_error("the order has already shipped")
    idx = next((i for i, (lid, _s, _q) in enumerate(o["lines"]) if lid == lineId), None)
    if idx is None:
        raise client_error(f"no line {lineId}")
    stock = ctx.fail_closed("inventory", lambda: {s: v[2] for s, v in CATALOG.items()})
    sku = o["lines"][idx][1]
    if quantity < 1 or quantity > stock[sku]:
        raise client_error(f"quantity must be 1 to {stock[sku]}")
    with ctx.store.lock:
        o["lines"][idx] = (lineId, sku, quantity)
    return {"orderId": orderId, "lineId": lineId, "quantity": quantity, "inStock": stock[sku]}


def build_list(_root, info, userId, prompt):
    ctx: Ctx = info.context
    if not prompt.strip():
        raise client_error("describe the project first")
    result = builder.build(prompt, userId, ctx.store.flags.enabled("genai_list_builder", userId), ctx.store.caller)
    if not result["items"]:
        raise client_error("no starter list for that description; try a deck, paint, faucet or shelving project")
    rows = item_rows(ctx, [(i["sku"], i["qty"]) for i in result["items"]])
    with ctx.store.lock:
        lid = f"list-{next(ctx.store.list_ids)}"
    ctx.fail_closed("lists", lambda: ctx.store.lists.setdefault(userId, []).append({"id": lid, "name": prompt.strip()[:40], "items": [(i["sku"], i["qty"]) for i in result["items"]]}))
    return with_total({"id": lid, "name": prompt.strip()[:40], "source": result["source"], "items": rows})


for _name, _fn in (("returnsDesk", returns_desk), ("lists", lists), ("proDashboard", pro_dashboard)):
    schema.query_type.fields[_name].resolve = _fn
for _name, _fn in (("startReturn", start_return), ("modifyOrder", modify_order), ("buildList", build_list)):
    schema.mutation_type.fields[_name].resolve = _fn
