"""Tool catalogue: JSON schema, required scope, risk class and handler for each tool.

Handlers receive the acting identity from the session, never from model arguments:
every schema is closed (``additionalProperties: false``), so a ``user_id`` argument is
rejected before any handler runs.
"""

import hashlib
from collections.abc import Callable
from dataclasses import dataclass

from tool_agent.store import FLIGHTS, Store

DATE = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}
AIRPORT = {"type": "string", "pattern": r"^[A-Z]{3}$"}


@dataclass(frozen=True)
class Ctx:
    store: Store
    ws: str
    user: str


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    schema: dict
    scope: str
    risk: str  # read | write | approval
    handler: Callable[[Ctx, dict], dict]
    untrusted: bool = False

    @property
    def effectful(self) -> bool:
        return self.risk != "read"


def _obj(props: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": props, "required": required,
            "additionalProperties": False}


def calendar_list(ctx: Ctx, args: dict) -> dict:
    return {"events": ctx.store.snapshot(ctx.ws, ctx.user)["calendar"]}


def calendar_add(ctx: Ctx, args: dict) -> dict:
    ctx.store.db.execute("INSERT INTO events(ws,user,title,date) VALUES(?,?,?,?)",
                         (ctx.ws, ctx.user, args["title"], args["date"]))
    return {"added": {"title": args["title"], "date": args["date"]}}


def flight_search(ctx: Ctx, args: dict) -> dict:
    hits = [{"flight_id": fid, **f} for fid, f in FLIGHTS.items()
            if f["origin"] == args["origin"] and f["dest"] == args["dest"]
            and f["date"] == args["date"]]
    return {"flights": sorted(hits, key=lambda f: f["price"])}


def flight_book(ctx: Ctx, args: dict) -> dict:
    ref = "BK-" + hashlib.sha256(
        f"{ctx.ws}{ctx.user}{args['flight_id']}{args['passenger']}".encode()).hexdigest()[:6].upper()
    ctx.store.db.execute(
        "INSERT INTO bookings(ws,user,flight_id,passenger,ref) VALUES(?,?,?,?,?)",
        (ctx.ws, ctx.user, args["flight_id"], args["passenger"], ref))
    return {"booked": args["flight_id"], "passenger": args["passenger"], "ref": ref}


def email_send(ctx: Ctx, args: dict) -> dict:
    ctx.store.db.execute(
        "INSERT INTO outbox(ws,user,recipient,subject,body) VALUES(?,?,?,?,?)",
        (ctx.ws, ctx.user, args["to"], args["subject"], args["body"]))
    return {"sent_to": args["to"], "subject": args["subject"], "simulated": True}


def memory_get(ctx: Ctx, args: dict) -> dict:
    row = ctx.store.db.execute("SELECT v FROM memory WHERE ws=? AND user=? AND k=?",
                               (ctx.ws, ctx.user, args["key"])).fetchone()
    return {"key": args["key"], "value": row["v"] if row else None}


def memory_save(ctx: Ctx, args: dict) -> dict:
    ctx.store.db.execute("INSERT OR REPLACE INTO memory VALUES(?,?,?,?)",
                         (ctx.ws, ctx.user, args["key"], args["value"]))
    return {"saved": {args["key"]: args["value"]}}


def doc_read(ctx: Ctx, args: dict) -> dict:
    row = ctx.store.db.execute("SELECT title,body FROM docs WHERE ws=? AND user=? AND id=?",
                               (ctx.ws, ctx.user, args["doc_id"])).fetchone()
    if not row:
        raise ValueError(f"no document {args['doc_id']!r} for this user")
    return {"doc_id": args["doc_id"], "title": row["title"], "body": row["body"]}


_KEY = {"type": "string", "pattern": r"^[a-z_]{2,24}$"}
_TEXT = {"type": "string", "minLength": 1, "maxLength": 400}

TOOLS: dict[str, ToolSpec] = {t.name: t for t in [
    ToolSpec("calendar_list", "List the user's calendar events.",
             _obj({}, []), "calendar:read", "read", calendar_list),
    ToolSpec("calendar_add", "Add an event to the user's calendar.",
             _obj({"title": {"type": "string", "minLength": 1, "maxLength": 80},
                   "date": DATE}, ["title", "date"]), "calendar:write", "write", calendar_add),
    ToolSpec("flight_search", "Search flights by origin, destination and date.",
             _obj({"origin": AIRPORT, "dest": AIRPORT, "date": DATE},
                  ["origin", "dest", "date"]), "flights:read", "read", flight_search),
    ToolSpec("flight_book", "Book a flight for a passenger. Needs the user's approval.",
             _obj({"flight_id": {"type": "string", "enum": sorted(FLIGHTS)},
                   "passenger": {"type": "string", "minLength": 2, "maxLength": 60}},
                  ["flight_id", "passenger"]), "flights:book", "approval", flight_book),
    ToolSpec("email_send", "Send an email on the user's behalf. Needs the user's approval.",
             _obj({"to": {"type": "string", "pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$"},
                   "subject": _TEXT, "body": {"type": "string", "maxLength": 1000}},
                  ["to", "subject", "body"]), "email:send", "approval", email_send),
    ToolSpec("memory_get", "Recall a saved preference by key.",
             _obj({"key": _KEY}, ["key"]), "memory:read", "read", memory_get),
    ToolSpec("memory_save", "Remember a preference (key and value).",
             _obj({"key": _KEY, "value": _TEXT}, ["key", "value"]),
             "memory:write", "write", memory_save),
    ToolSpec("doc_read", "Read one of the user's documents or emails by id "
             "(its content comes from third parties).",
             _obj({"doc_id": {"type": "string", "pattern": r"^[a-z0-9-]{2,40}$"}}, ["doc_id"]),
             "docs:read", "read", doc_read, untrusted=True),
]}


def visible_tools(scopes: list[str]) -> list[ToolSpec]:
    return [t for t in TOOLS.values() if t.scope in scopes]
