"""The reusable connector: one set of tools, pointed at any back-end by configuration."""
import hmac
from hashlib import sha256
from urllib.parse import quote

from . import backend
from .partners import PARTNERS, auth_header

TOOLS = {
    "find_customer": ("Look up the caller by phone number.", {"phone": "string"}),
    "get_order": ("Read one order.", {"order_id": "string"}),
    "create_refund": ("Refund an order.", {"order_id": "string", "amount": "number"}),
    "open_ticket": ("Hand the conversation to a person.", {"summary": "string"}),
}


class ToolError(Exception):
    pass


def pick(data: dict, dotted: str):
    for part in dotted.split("."):
        if not isinstance(data, dict) or part not in data:
            return None
        data = data[part]
    return data


class Connector:
    def __init__(self, pid: str, config: dict, trace: list):
        self.pid, self.config, self.trace = pid, config, trace
        self.calls: list[str] = []

    def request(self, tool: str, method: str, path: str, body: dict | None = None) -> dict:
        self.calls.append(tool)
        headers = auth_header(self.config["auth_scheme"], PARTNERS[self.pid]["secret"])
        status, data = backend.call(self.pid, method, path, headers, body)
        self.trace.append({"step": "tool", "name": tool, "detail": f"{method} {path} -> {status}",
                           "data": {"sent_auth": self.config["auth_scheme"], "response": data}})
        if status == 401:
            raise ToolError(f"{tool}: the back-end refused the sign-in (401). "
                            f"The connector sent '{self.config['auth_scheme']}' authentication.")
        if status == 404:
            return {}
        return data

    def mapped(self, tool: str, data: dict, fields: tuple) -> dict:
        out = {f: pick(data, self.config[f]) for f in fields}
        missing = [f for f, v in out.items() if v is None]
        if missing:
            raise ToolError(f"{tool}: " + "; ".join(f"field '{f}' is mapped to '{self.config[f]}'" for f in missing)
                            + f", which the response does not contain. It contains: {', '.join(paths(data))}.")
        return out

    def find_customer(self, phone: str) -> dict:
        data = self.request("find_customer", "GET", f"/customers/{quote(phone, safe='+-')}")
        return self.mapped("find_customer", data, ("customer_id", "customer_name")) if data else {}

    def get_order(self, order_id: str) -> dict:
        data = self.request("get_order", "GET", f"/orders/{quote(order_id, safe='-')}")
        if not data:
            return {}
        return self.mapped("get_order", data, ("order_owner", "order_status", "order_total", "order_item"))

    def create_refund(self, order_id: str, amount: float) -> dict:
        return self.request("create_refund", "POST", "/refunds", {"order": order_id, "amount": amount})

    def open_ticket(self, summary: str) -> dict:
        return self.request("open_ticket", "POST", "/tickets",
                            {"queue": self.config["handoff_queue"], "summary": summary})

    def accept_webhook(self, timestamp: str, body: str, signature: str) -> bool:
        payload = body if self.config["signature_payload"] == "body" else f"{timestamp}.{body}"
        expected = hmac.new(PARTNERS[self.pid]["webhook_secret"].encode(), payload.encode(), sha256).hexdigest()
        ok = hmac.compare_digest(expected, signature)
        self.trace.append({"step": "webhook", "name": "order update",
                           "detail": f"signature over '{self.config['signature_payload']}' -> "
                                     + ("accepted" if ok else "rejected"), "data": {"body": body}})
        return ok


def paths(data: dict, prefix: str = "") -> list[str]:
    out: list[str] = []
    for k, v in data.items():
        out += paths(v, f"{prefix}{k}.") if isinstance(v, dict) else [prefix + k]
    return out
