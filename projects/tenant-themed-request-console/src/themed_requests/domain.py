"""Authorization and business rules. All data is made up."""

from collections import OrderedDict
from datetime import UTC, datetime
from typing import Any

TENANTS = {
    "harbor": {
        "name": "Harbor Sample Plan",
        "theme": {"primary": "#0b5c8a", "secondary": "#7a3e00", "background": "#f4f8fb",
                  "radius": 4, "font": "sans", "density": "comfortable"},
    },
    "juniper": {
        "name": "Juniper Sample Clinic",
        "theme": {"primary": "#2e6b3f", "secondary": "#6d2e6b", "background": "#f6f8f1",
                  "radius": 14, "font": "serif", "density": "comfortable"},
    },
    "copper": {
        "name": "Copperfield Sample Pharmacy",
        "theme": {"primary": "#8a3b12", "secondary": "#1f4e79", "background": "#fbf6f2",
                  "radius": 0, "font": "sans", "density": "compact"},
    },
}

ROLES = {"member": "Member (customer)", "partner": "Pharmacy (partner)",
         "staff": "Benefits staff (internal)"}

MEDICINES = {"sample-statin": ("Sampletor 20 mg", 0.21), "sample-inhaler": ("Breathex inhaler", 9.40),
             "sample-biologic": ("Demolimab pen", 612.00)}
MEMBERS = ["Jordan Rivers", "Sam Okafor"]
REASONS = {"tried-others": "Other medicines did not work", "allergy": "Allergy or side effect",
           "dose": "Needs a different quantity"}
DECISIONS = {"approve": "Approve", "decline": "Decline"}

_medicine = {"name": "medicine", "label": "Medicine", "type": "choice",
             "options": {k: v[0] for k, v in MEDICINES.items()}}

INTERACTIONS: dict[str, dict[str, Any]] = {
    "price.check": {
        "title": "Check a price", "kind": "immediate", "roles": ["member", "partner", "staff"],
        "fields": [_medicine,
                   {"name": "quantity", "label": "Quantity", "type": "integer",
                    "min": 1, "max": 180}],
    },
    "exception.request": {
        "title": "Ask for a coverage exception", "kind": "review",
        "roles": ["member", "partner"],
        "fields": [_medicine,
                   {"name": "reason", "label": "Reason", "type": "choice", "options": REASONS},
                   {"name": "note", "label": "Note for the reviewer (optional)", "type": "text",
                    "max": 200, "optional": True}],
    },
    "exception.decide": {
        "title": "Decide a request", "kind": "immediate", "roles": ["staff"],
        "fields": [{"name": "request_id", "label": "Request", "type": "text", "max": 12},
                   {"name": "decision", "label": "Decision", "type": "choice",
                    "options": DECISIONS},
                   {"name": "note", "label": "Reason given to the member", "type": "text",
                    "max": 200, "optional": True}],
    },
}

MAX_SESSIONS = 300
MAX_REQUESTS = 20


class Refused(Exception):
    def __init__(self, code: str, message: str, field: str | None = None, status: int = 422):
        super().__init__(message)
        self.code, self.message, self.field, self.status = code, message, field, status


class Store:
    def __init__(self) -> None:
        self.sessions: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()

    def requests(self, session: str) -> list[dict[str, Any]]:
        if session not in self.sessions:
            self.sessions[session] = []
            while len(self.sessions) > MAX_SESSIONS:
                self.sessions.popitem(last=False)
        self.sessions.move_to_end(session)
        return self.sessions[session]


def check_context(tenant: str, role: str) -> None:
    if tenant not in TENANTS:
        raise Refused("unknown_tenant", "No such organisation.", "tenant", 404)
    if role not in ROLES:
        raise Refused("unknown_role", "No such role.", "role", 403)


def contract(role: str) -> list[dict[str, Any]]:
    return [{"id": i, **{k: v for k, v in spec.items() if k != "roles"}}
            for i, spec in INTERACTIONS.items() if role in spec["roles"]]


def validate(spec: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    known = {f["name"] for f in spec["fields"]}
    for name in values:
        if name not in known:
            raise Refused("unknown_field", "This field is not part of the interaction.", name)
    clean: dict[str, Any] = {}
    for f in spec["fields"]:
        name, value, label = f["name"], values.get(f["name"]), f["label"]
        if value is None or (isinstance(value, str) and not value.strip()):
            if not f.get("optional"):
                raise Refused("required", f"{label} is required.", name)
            clean[name] = ""
        elif f["type"] == "integer":
            if type(value) is not int or not f["min"] <= value <= f["max"]:
                raise Refused("out_of_range",
                              f"{label} must be a whole number from {f['min']} to {f['max']}.",
                              name)
            clean[name] = value
        elif not isinstance(value, str):
            raise Refused("wrong_type", f"{label} must be text.", name)
        elif f["type"] == "choice":
            if value not in f["options"]:
                raise Refused("not_a_choice", f"{label} is not one of the choices.", name)
            clean[name] = value
        else:
            if len(value) > f["max"]:
                raise Refused("too_long", f"{label} is limited to {f['max']} characters.", name)
            clean[name] = value.strip()
    return clean


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def view(r: dict[str, Any], role: str) -> dict[str, Any]:
    """What one role may see of a request; anything left out never reaches the browser."""
    first, last = r["member"].split()
    out = {
        "id": r["id"], "status": r["status"], "medicine": MEDICINES[r["medicine"]][0],
        "member": r["member"] if role != "partner" else f"{first[0]}. {last[0]}.",
        "events": [{"at": e["at"], "text": e["text"]} for e in r["events"]],
    }
    if role != "partner":
        out["reason"] = REASONS[r["reason"]]
        out["decision_note"] = r["decision_note"]
    if role == "staff":
        out["note"] = r["note"]
        out["filed_by"] = ROLES[r["filed_by"]]
    return out


def visible(store: Store, session: str, tenant: str, role: str) -> list[dict[str, Any]]:
    check_context(tenant, role)
    rows = [r for r in store.requests(session) if r["tenant"] == tenant]
    if role == "member":
        rows = [r for r in rows if r["member"] == MEMBERS[0]]
    if role == "partner":
        rows = [r for r in rows if r["filed_by"] == "partner"]
    return [view(r, role) for r in reversed(rows)]


def run(store: Store, session: str, tenant: str, role: str, interaction: str,
        values: dict[str, Any]) -> dict[str, Any]:
    check_context(tenant, role)
    spec = INTERACTIONS.get(interaction)
    if spec is None:
        raise Refused("unknown_interaction", "No such interaction.", status=404)
    if role not in spec["roles"]:
        raise Refused("not_allowed", f"{ROLES[role]} may not do this.", status=403)
    data = validate(spec, values)
    rows = store.requests(session)

    if interaction == "price.check":
        name, unit = MEDICINES[data["medicine"]]
        total = round(unit * data["quantity"], 2)
        covered = data["medicine"] != "sample-biologic"
        pay = round(total * (0.2 if covered else 1.0), 2)
        text = (f"{name}, quantity {data['quantity']}: you pay ${pay:,.2f} of ${total:,.2f}."
                + ("" if covered else " Not covered without an approved exception."))
        return {"status": "done", "message": text}

    if interaction == "exception.request":
        if len(rows) >= MAX_REQUESTS:
            raise Refused("limit", "This demo keeps at most 20 requests. Reload to start over.")
        member = MEMBERS[0] if role == "member" else MEMBERS[1]
        if any(r["tenant"] == tenant and r["member"] == member
               and r["medicine"] == data["medicine"] and r["status"] == "pending" for r in rows):
            raise Refused("already_pending", "A request for this medicine is already waiting.",
                          "medicine", 409)
        rid = f"R-{1001 + len(rows)}"
        rows.append({"id": rid, "tenant": tenant, "member": member, "filed_by": role,
                     "status": "pending", "decision_note": "", **data,
                     "events": [{"at": _now(), "text": "Received"},
                                {"at": _now(), "text": "Waiting for a reviewer"}]})
        return {"status": "pending", "request_id": rid,
                "message": f"Request {rid} was received. A reviewer decides it, which can take "
                           "hours or days. You can leave and come back."}

    r = next((r for r in rows if r["id"] == data["request_id"] and r["tenant"] == tenant), None)
    if r is None:
        raise Refused("not_found", "No such request in this organisation.", "request_id", 404)
    if r["status"] != "pending":
        raise Refused("already_decided", "This request was already decided.", "request_id", 409)
    if data["decision"] == "decline" and not data["note"]:
        raise Refused("required", "Give a reason when declining.", "note")
    r["status"] = "approved" if data["decision"] == "approve" else "declined"
    r["decision_note"] = data["note"]
    r["events"].append({"at": _now(), "text": f"{r['status'].capitalize()} by benefits staff"})
    return {"status": "done", "message": f"Request {r['id']} {r['status']}."}
