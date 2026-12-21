from __future__ import annotations

import os
import uuid

from flask import Flask, jsonify, request, send_from_directory
from graphql import graphql_sync, parse
from graphql.error import GraphQLSyntaxError

from . import builder, slo
from .gql import Ctx, Store, schema

STATIC = os.path.join(os.path.dirname(__file__), "static")

EXPERIMENTS = {
    "inventory-down": {"title": "Stock service down", "fault": ("inventory", "down"), "expect": "Returns desk stays up with stock shown as unknown (graceful degradation); no request fails.", "query": 'query { returnsDesk(orderId: "ord-1001") { status lines { name returnable inStock } } }', "pass": lambda r: r["failed"] == 0 and r["degraded"] > 0},
    "orders-down": {"title": "Orders service down", "fault": ("orders", "down"), "expect": "Orders is critical, so requests fail. The circuit breaker opens and the burn-rate alert pages.", "query": 'query { returnsDesk(orderId: "ord-1001") { status } }', "pass": lambda r: r["failed"] > 0 and r["alerts"] > 0 and r["breaker_opened"]},
    "catalog-slow": {"title": "Catalog 900 ms slower", "fault": ("catalog", "slow"), "expect": "Calls exceed the 400 ms timeout; the breaker trips after 5 and sheds load instead of piling up.", "query": 'query { lists(userId: "u-ana") { name total } }', "pass": lambda r: r["failed"] > 0 and r["breaker_opened"]},
    "policy-flaky": {"title": "Returns policy flaky (50% 503)", "fault": ("returns-policy", "flaky"), "expect": "Read path degrades per request; the SLO stays inside budget only if retries are not needed.", "query": 'query { returnsDesk(orderId: "ord-1001") { lines { name returnable } } }', "pass": lambda r: r["failed"] == 0 and r["degraded"] > 0},
}


def create_app(caller=builder.call_gateway) -> Flask:
    app = Flask(__name__, static_folder=None)
    store = Store(caller)
    monitor = slo.Slo()

    def execute(query: str, variables=None, user: str = "anonymous", operation: str | None = None) -> dict:
        ctx = Ctx(store, user)
        result = graphql_sync(schema, query, variable_values=variables, context_value=ctx, operation_name=operation)
        data = result.data
        errors = [{"message": e.message, "code": (e.extensions or {}).get("code", "INTERNAL")} for e in result.errors or []]
        op = "unknown"
        try:
            doc = parse(query)
            first = doc.definitions[0].selection_set.selections[0]
            op = f"{doc.definitions[0].operation.value} {first.name.value}"
        except (GraphQLSyntaxError, AttributeError, IndexError):
            pass
        ms = ctx.total_ms()
        if not (result.errors and all((e.extensions or {}).get("code") == "BAD_REQUEST" for e in result.errors) and not ctx.server_error):
            monitor.record(op, not ctx.server_error and not any(e["code"] == "INTERNAL" for e in errors), ctx.degraded, ms, uuid.uuid4().hex[:8])
        body = {"data": data, "extensions": {"degraded": ctx.degraded, "latencyMs": ms}}
        if errors:
            body["errors"] = errors
        return body

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.get("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    @app.get("/favicon.ico")
    def favicon():
        return "", 204

    @app.get("/static/<path:name>")
    def static_files(name):
        return send_from_directory(STATIC, name)

    @app.post("/graphql")
    def graphql():
        p = request.get_json(silent=True) or {}
        if not isinstance(p.get("query"), str):
            return jsonify(errors=[{"message": "query is required"}]), 400
        user = request.headers.get("x-user", "anonymous")[:40]
        return jsonify(execute(p["query"], p.get("variables"), user, p.get("operationName")))

    @app.get("/api/state")
    def state():
        user = request.args.get("user", "u-ana")
        return jsonify(slo=monitor.snapshot(), upstreams=[u.state() for u in store.upstreams.values()], flags=store.flags.view(user), user=user)

    @app.post("/api/fault")
    def fault():
        p = request.get_json(silent=True) or {}
        up = store.upstreams.get(p.get("service"))
        if up is None or p.get("mode") not in ("ok", "down", "slow", "flaky"):
            return jsonify(error="service and mode (ok, down, slow, flaky) required"), 422
        up.mode = p["mode"]
        up.consecutive = 0
        up.open_for = 0
        return jsonify(up.state())

    @app.post("/api/flag")
    def flag():
        p = request.get_json(silent=True) or {}
        try:
            store.flags.set(p.get("flag", ""), p.get("percent"), p.get("killed"))
        except (KeyError, ValueError, TypeError):
            return jsonify(error="unknown flag or bad value"), 422
        return jsonify(store.flags.view(p.get("user", "u-ana")))

    @app.post("/api/experiment")
    def experiment():
        name = (request.get_json(silent=True) or {}).get("name")
        ex = EXPERIMENTS.get(name)
        if ex is None:
            return jsonify(error=f"experiment one of {sorted(EXPERIMENTS)}"), 422
        svc, mode = ex["fault"]
        up = store.upstreams[svc]
        monitor.reset()
        calls0, failures0 = up.calls, up.failures
        up.mode, up.consecutive, up.open_for = mode, 0, 0
        opened = False
        failed = degraded = 0
        for i in range(40):
            body = execute(ex["query"], user=f"load-{i}")
            failed += 1 if "errors" in body else 0
            degraded += 1 if body["extensions"]["degraded"] else 0
            opened = opened or up.open_for > 0
        up.mode, up.consecutive, up.open_for = "ok", 0, 0
        snap = monitor.snapshot()
        r = {"requests": 40, "failed": failed, "degraded": degraded, "breaker_opened": opened, "alerts": len(snap["alerts"]), "upstream_calls": up.calls - calls0, "upstream_failures": up.failures - failures0}
        return jsonify(name=name, title=ex["title"], expectation=ex["expect"], result=r, passed=bool(ex["pass"](r)), slo=snap)

    @app.post("/api/traffic")
    def traffic():
        mix = ['query { returnsDesk(orderId: "ord-1001") { status lines { name returnable inStock } } }', 'query { lists(userId: "u-ana") { name total } }', 'query { proDashboard(accountId: "pro-77") { company creditAvailable } }']
        failed = 0
        for i in range(30):
            body = execute(mix[i % 3], user=f"load-{i}")
            failed += 1 if "errors" in body else 0
        return jsonify(sent=30, failed=failed, slo=monitor.snapshot())

    @app.post("/api/reset")
    def reset():
        store.reset()
        monitor.reset()
        return jsonify(ok=True)

    return app
