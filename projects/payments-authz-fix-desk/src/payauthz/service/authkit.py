"""One place that answers: may this caller do this to this record?"""
from .errors import Forbidden, Invalid, NotFound

# Deny by default: an action that is not listed here is refused for everyone.
POLICY = {
    "transfer:read": {"viewer", "operator", "approver"},
    "transfer:create": {"operator"},
    "payment:refund": {"operator"},
    "payout:approve": {"approver"},
    "webhook:write": {"operator"},
    "ledger:adjust": {"service:settlement"},
}


def _identity(who):
    return f"service:{who['name']}" if who["kind"] == "service" else who["role"]


def authorize(who, action):
    if _identity(who) not in POLICY.get(action, set()):
        raise Forbidden(f"{_identity(who)} may not {action}")


def load(db, table, record_id, who, action):
    """Fetch a record only if the caller may do `action` on it."""
    authorize(who, action)
    record = db[table].get(record_id)
    # Another tenant's record and a missing record look the same, so ids cannot be probed.
    if record is None or (who["kind"] == "user" and record["org"] != who["org"]):
        raise NotFound(f"no such record in {table}")
    return record


def second_person(who, record):
    if record["created_by"] == who["name"]:
        raise Forbidden("the person who created this cannot approve it")


def only(body, allowed):
    extra = sorted(set(body) - set(allowed))
    if extra:
        raise Invalid(f"fields not writable: {', '.join(extra)}")
    return dict(body)


def public(handler):
    """Marks an endpoint that is open on purpose, so the CI check can tell it from a forgotten one."""
    handler.is_public = True
    return handler
