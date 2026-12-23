"""The partner's own CRM and order system, simulated: it answers like theirs would and knows nothing about the config."""
import hmac
from hashlib import sha256
from urllib.parse import unquote

from .partners import PARTNERS, auth_header


def nest(shape: dict, values: dict) -> dict:
    out: dict = {}
    for key, value in values.items():
        node = out
        *parents, leaf = shape[key].split(".")
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = value
    return out


def call(pid: str, method: str, path: str, headers: dict, body: dict | None = None) -> tuple[int, dict]:
    p = PARTNERS[pid]
    wanted = auth_header(p["auth"], p["secret"])
    if any(headers.get(k) != v for k, v in wanted.items()):
        return 401, {"error": "missing or unrecognised credentials"}
    parts = [unquote(s) for s in path.strip("/").split("/")]
    if method == "GET" and parts[0] == "customers" and len(parts) == 2:
        found = p["customers"].get(parts[1])
        if not found:
            return 404, {"error": "no customer with that phone"}
        return 200, nest(p["shape"], {"customer_id": found[0], "customer_name": found[1]})
    if method == "GET" and parts[0] == "orders" and len(parts) == 2:
        found = p["orders"].get(parts[1])
        if not found:
            return 404, {"error": "no such order"}
        owner, status, total, item = found
        return 200, nest(p["shape"], {"order_owner": owner, "order_status": status, "order_total": total,
                                      "order_item": item})
    if method == "POST" and parts == ["refunds"] and body:
        return 201, {"refund_id": f"RF-{body['order']}", "amount": body["amount"]}
    if method == "POST" and parts == ["tickets"] and body:
        return 201, {"ticket_id": "TK-1", "queue": body["queue"]}
    return 404, {"error": "no such route"}


def sign(pid: str, timestamp: str, body: str) -> str:
    """How this partner's system signs its order webhooks."""
    p = PARTNERS[pid]
    payload = body if p["signature_payload"] == "body" else f"{timestamp}.{body}"
    return hmac.new(p["webhook_secret"].encode(), payload.encode(), sha256).hexdigest()
