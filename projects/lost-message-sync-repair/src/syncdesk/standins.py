"""Two small made-up HTTP services in memory: one speaks like an open work tracker's public API, one like an old ticket system.

Routes under /_demo exist only for this page: they create a visitor's copy of the data and hand over
the messages the service has signed, so that the page can lose, repeat or reorder them on the way.
"""

import hashlib
import hmac
import json
import re
import threading
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs

from . import mapping

PROJECT_ID = "9c0e0000-0000-4000-8000-000000000001"
MEMBER_ID = "3b0e0000-0000-4000-8000-000000000001"
CONNECTOR_ID = "3b0e0000-0000-4000-8000-000000000002"
CONNECTOR_NAME = "sync-connector"
REASONS = {200: "OK", 204: "No Content", 400: "Bad Request", 401: "Unauthorized", 404: "Not Found",
           503: "Service Unavailable"}


class Service:
    def __init__(self, keys: dict):
        self.keys = keys  # secret key -> who holds it
        self.worlds = {}
        self.down = set()
        self.lock = threading.Lock()

    def __call__(self, environ, start_response):
        method, path = environ["REQUEST_METHOD"], environ["PATH_INFO"]
        length = int(environ.get("CONTENT_LENGTH") or 0)
        body = json.loads(environ["wsgi.input"].read(length)) if length else None
        query = {k: v[0] for k, v in parse_qs(environ.get("QUERY_STRING", "")).items()}
        with self.lock:
            status, answer = self.route(method, path, query, body, environ)
        raw = b"" if answer is None else json.dumps(answer).encode()
        start_response(f"{status} {REASONS[status]}", [("Content-Type", "application/json"),
                                                       ("Content-Length", str(len(raw)))])
        return [raw]

    def route(self, method, path, query, body, environ):
        if path == "/health":
            return 200, {"ok": True}
        if match := re.fullmatch(r"/_demo/([a-z0-9]+)", path):
            if method == "DELETE":
                self.worlds.pop(match[1], None)
                return 204, None
            self.worlds[match[1]] = self.new_world(body) | {"secret": body["secret"], "queue": [], "clock": None}
            return 204, None
        if match := re.fullmatch(r"/_demo/([a-z0-9]+)/messages", path):
            world = self.worlds[match[1]]
            queue, world["queue"] = world["queue"], []
            copies = int(query.get("copies", 1))
            return 200, [[self.sign(world, event) for _ in range(copies)] for event in queue]
        return self.api(method, path, query, body, environ)

    def tick(self, world) -> str:
        """A time stamp that is later than every earlier one of this copy."""
        now = datetime.now(UTC)
        if world["clock"] and now <= world["clock"]:
            now = world["clock"] + timedelta(microseconds=1)
        world["clock"] = now
        return now.isoformat()

    def signature(self, world, raw: str) -> str:
        return hmac.new(world["secret"].encode(), raw.encode(), hashlib.sha256).hexdigest()


class Tracker(Service):
    """Work items, shaped after the v2 work item endpoints and v2 webhooks."""

    def new_world(self, body):
        items = {}
        for job in body["jobs"]:
            item_id = str(uuid.uuid4())
            items[item_id] = {
                "id": item_id, "project_id": PROJECT_ID, "identifier": job["ref"],
                "external_source": "oldsys", "external_id": job["key"],
                "updated_at": "2026-12-01T00:00:00+00:00", "updated_by_id": None,
            } | mapping.to_item({k: job[k] for k in ("title", "priority", "status", "due")})
        return {"items": items, "workspace_id": str(uuid.uuid4()), "webhook_id": str(uuid.uuid4())}

    def api(self, method, path, query, body, environ):
        match = re.fullmatch(r"/api/v2/workspaces/([a-z0-9]+)/projects/([0-9a-f-]+)/work-items/(?:([^/]+)/)?", path)
        if not match or match[1] not in self.worlds or match[2] != PROJECT_ID:
            return 404, {"code": "not_found"}
        slug, item_id = match[1], match[3]
        user = self.keys.get(environ.get("HTTP_X_API_KEY", ""))
        if not user:
            return 401, {"code": "unauthorized"}
        if slug in self.down:
            return 503, {"code": "unavailable"}
        world = self.worlds[slug]
        if not item_id:
            per_page, offset = min(int(query.get("per_page", 50)), 200), int(query.get("offset", 0))
            rows = list(world["items"].values())
            following = offset + per_page
            return 200, {"data": rows[offset:following], "total_count": len(rows),
                         "next": following if following < len(rows) else None,
                         "previous": max(offset - per_page, 0) if offset else None,
                         "pagination": {"style": "offset"}}
        item = world["items"].get(item_id) or next(
            (i for i in world["items"].values() if i["identifier"] == item_id), None)
        if not item:
            return 404, {"code": "not_found"}
        if method == "PATCH":
            self.patch(world, item, body, user)
        return 200, item

    def patch(self, world, item, body, user):
        allowed = ("name", "priority", "state_id", "target_date")
        previous = {k: item[k] for k, v in body.items() if k in allowed and item[k] != v}
        if not previous:
            return
        previous["updated_at"] = item["updated_at"]
        item.update({k: body[k] for k in previous if k in body})
        item.update(updated_at=self.tick(world), updated_by_id=user)
        world["queue"].append({
            "version": "v2", "event_id": str(uuid.uuid4()), "entity_id": item["id"], "entity_type": "issue",
            "event": "workitem.updated", "webhook_id": world["webhook_id"], "workspace_id": world["workspace_id"],
            "data": dict(item), "previous_attributes": previous,
        })

    def sign(self, world, event):
        """One delivery attempt: a new delivery_id, the same event_id."""
        delivery = str(uuid.uuid4())
        raw = json.dumps(event | {"delivery_id": delivery})
        return {"body": raw, "headers": {
            "Content-Type": "application/json", "User-Agent": "Autopilot", "X-Plane-Delivery": delivery,
            "X-Plane-Event": event["event"], "X-Plane-Signature": self.signature(world, raw)}}


class OldSystem(Service):
    """A made-up ticket system with its own names, number codes and date style."""

    def new_world(self, body):
        return {"tickets": {
            job["key"]: {"number": job["key"], "changed_by": "import", "changed_at": "2026-12-01T00:00:00+00:00"}
            | mapping.to_ticket({k: job[k] for k in ("title", "priority", "status", "due")})
            for job in body["jobs"]}}

    def api(self, method, path, query, body, environ):
        match = re.fullmatch(r"/v1/([a-z0-9]+)/tickets(?:/([A-Z0-9-]+))?", path)
        if not match or match[1] not in self.worlds:
            return 404, {"error": "no such ticket list"}
        account, number = match[1], match[2]
        who = self.keys.get(environ.get("HTTP_AUTHORIZATION", "").removeprefix("Token "))
        if not who:
            return 401, {"error": "bad token"}
        if account in self.down:
            return 503, {"error": "down for maintenance"}
        world = self.worlds[account]
        if not number:
            page, size = int(query.get("page", 1)), 10
            rows = list(world["tickets"].values())
            return 200, {"tickets": rows[(page - 1) * size:page * size], "page": page,
                         "pages": -(-len(rows) // size), "total": len(rows)}
        ticket = world["tickets"].get(number)
        if not ticket:
            return 404, {"error": "no such ticket"}
        if method == "POST":
            before = {k: ticket[k] for k, v in body.items()
                      if k in ("subject", "urgency", "stage", "due") and ticket[k] != v}
            if before:
                ticket.update({k: body[k] for k in before})
                ticket.update(changed_by=who, changed_at=self.tick(world))
                world["queue"].append({"notice_id": str(uuid.uuid4()), "ticket": dict(ticket), "before": before})
        return 200, ticket

    def sign(self, world, event):
        raw = json.dumps(event)
        return {"body": raw, "headers": {"Content-Type": "application/json",
                                         "X-Desk-Signature": self.signature(world, raw)}}
