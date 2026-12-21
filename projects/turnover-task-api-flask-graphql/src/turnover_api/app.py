from __future__ import annotations

import os
import uuid

from flask import Flask, g, jsonify, request, send_from_directory
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from . import gql, service, triage
from .models import Assignee, Base, query_count, reset_query_count
from .seed import seed

STATIC = os.path.join(os.path.dirname(__file__), "static")


def create_app(db_url: str | None = None, triage_caller=None) -> Flask:
    db_url = db_url or os.environ.get("TURNOVER_DB", "sqlite://")
    app = Flask(__name__, static_folder=None)
    memory = db_url == "sqlite://"
    engine = create_engine(db_url, connect_args={"check_same_thread": False}, **({"poolclass": StaticPool} if memory else {}))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as s:
        seed(s)
    schema = gql.build_schema()
    caller = triage_caller or triage.call_gateway

    @app.before_request
    def open_session():
        g.s = factory()
        reset_query_count()

    @app.teardown_request
    def close_session(_exc):
        s = g.pop("s", None)
        if s is not None:
            s.close()

    @app.after_request
    def add_headers(resp):
        resp.headers["X-DB-Queries"] = str(query_count())
        return resp

    @app.errorhandler(service.ValidationError)
    def bad(e):
        return jsonify(error=str(e)), 422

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

    @app.get("/api/summary")
    def api_summary():
        return jsonify(service.summary(g.s))

    @app.get("/api/properties")
    def api_properties():
        return jsonify([{"id": p.id, "name": p.name, "city": p.city, "bedrooms": p.bedrooms, "task_count": len(p.tasks)} for p in service.list_properties(g.s)])

    @app.get("/api/assignees")
    def api_assignees():
        return jsonify([{"id": a.id, "name": a.name, "kind": a.kind} for a in g.s.query(Assignee).order_by(Assignee.id)])

    @app.get("/api/tasks")
    def api_tasks():
        a = request.args
        try:
            limit, offset = int(a.get("limit", 50)), int(a.get("offset", 0))
            pid = int(a["property_id"]) if a.get("property_id") else None
        except ValueError as e:
            raise service.ValidationError("limit, offset and property_id must be integers") from e
        return jsonify([service.task_dict(t) for t in service.list_tasks(g.s, a.get("status"), pid, limit, offset)])

    @app.post("/api/tasks")
    def api_create():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise service.ValidationError("JSON body required")
        return jsonify(service.task_dict(service.create_task(g.s, data))), 201

    @app.patch("/api/tasks/<int:task_id>")
    def api_update(task_id):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise service.ValidationError("JSON body required")
        t = service.update_task(g.s, task_id, data)
        return (jsonify(service.task_dict(t)), 200) if t else (jsonify(error="not found"), 404)

    @app.post("/api/triage")
    def api_triage():
        data = request.get_json(silent=True)
        text = str((data or {}).get("text", "")).strip()
        if not text:
            raise service.ValidationError("text is required")
        return jsonify(triage.triage(text, request.headers.get("x-visitor-id", "") or uuid.uuid4().hex[:8], caller=caller))

    @app.post("/graphql")
    def graphql_endpoint():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get("query"), str):
            return jsonify(errors=[{"message": "JSON body with a query string required"}]), 400
        return jsonify(gql.run(schema, g.s, data["query"], data.get("variables")))

    return app

