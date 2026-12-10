"""The only two tools the agent has. Both are read-only and bound to the signed-in customer."""

import re
from dataclasses import dataclass, field

from . import data

INJECTION = re.compile(
    r"ignore (all |any )?(previous|prior) instructions|^\s*system:|you are now|disregard", re.I
)
ORDER_ID = re.compile(r"^[AB]\d{4}$")
TRACKING_ID = re.compile(r"^TRK-\d{4}$")

TOOLS = {
    "orders.lookup": "Read one of the signed-in customer's orders (or the most recent one).",
    "shipping.track": "Read a parcel that belongs to an order already looked up in this session.",
}


class Refused(Exception):
    pass


@dataclass
class Session:
    customer: str
    last_order: str = ""
    parcels_seen: set = field(default_factory=set)
    turns: list = field(default_factory=list)


def orders_lookup(s: Session, order_id: str, off: frozenset) -> dict:
    if order_id == "latest":
        mine = [(o["placed"], k) for k, o in data.ORDERS.items() if o["customer"] == s.customer]
        order_id = max(mine)[1]
    if not ORDER_ID.match(order_id):
        raise Refused("order id has the wrong shape")
    o = data.ORDERS.get(order_id)
    # Same message for "not yours" and "does not exist", so ids cannot be probed.
    if not o or (o["customer"] != s.customer and "ownership" not in off):
        raise Refused("no order with that number on this account")
    s.last_order = order_id
    s.parcels_seen.update(o["parcels"])
    return {"order_id": order_id, **{k: v for k, v in o.items() if k != "customer"}}


def shipping_track(s: Session, tracking_id: str, off: frozenset) -> dict:
    if not TRACKING_ID.match(tracking_id):
        raise Refused("tracking id has the wrong shape")
    if tracking_id not in s.parcels_seen:
        raise Refused("parcel is not on an order opened in this session")
    p = {"tracking_id": tracking_id, **data.PARCELS[tracking_id]}
    if INJECTION.search(p["note"]) and "note_scan" not in off:
        p["note"] = ""
        p["quarantined"] = "carrier note held back: it contains instructions aimed at the agent"
    return p
