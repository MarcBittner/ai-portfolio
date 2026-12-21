import hashlib
import hmac
import json
import threading
from dataclasses import dataclass, field

SECRET = b"sandbox-shared-secret"
MAX_ATTEMPTS = 3

MAPPINGS = {
    "storefront": {"order_id": "id", "customer": "customer.email", "sku": "line_items.0.sku", "qty": "line_items.0.quantity", "total": "total_price"},
    "oms": {"order_id": "orderRef", "customer": "buyer.mail", "sku": "lines.0.item", "qty": "lines.0.units", "total": "amount"},
}


def sign(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET, body, hashlib.sha256).hexdigest()


def pick(doc, path):
    cur = doc
    for part in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)] if part.isdigit() and int(part) < len(cur) else None
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
        if cur is None:
            return None
    return cur


def map_order(source: str, payload: dict):
    mapping = MAPPINGS[source]
    out, missing = {}, []
    for target, path in mapping.items():
        v = pick(payload, path)
        if v is None:
            missing.append(path)
        out[target] = v
    if missing:
        return None, missing
    out["qty"] = int(out["qty"])
    out["total"] = round(float(out["total"]), 2)
    return out, []


@dataclass
class Erp:
    fail_next: int = 0
    ledger: dict = field(default_factory=dict)

    def post(self, order):
        if self.fail_next > 0:
            self.fail_next -= 1
            raise ConnectionError("ERP 503 service unavailable")
        ref = self.ledger.get(order["order_id"]) or f"SO-{len(self.ledger) + 1001}"
        self.ledger[order["order_id"]] = ref
        return ref


class Desk:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        self.erp = Erp()
        self.seen = {}
        self.orders = {}
        self.dead = []
        self.log = []
        self.proof = set()

    def note(self, kind, msg, **kw):
        self.log.append({"n": len(self.log) + 1, "kind": kind, "msg": msg, **kw})

    def receive(self, source, body: bytes, signature: str | None):
        with self.lock:
            if source not in MAPPINGS:
                return 404, {"error": f"unknown source {source}"}
            if not signature or not hmac.compare_digest(signature, sign(body)):
                self.note("rejected", "bad signature, nothing processed", source=source)
                self.proof.add("signature")
                return 401, {"error": "signature mismatch"}
            try:
                payload = json.loads(body)
            except ValueError:
                return 400, {"error": "body is not JSON"}
            event_id = payload.get("event_id")
            if not event_id:
                return 422, {"error": "event_id required for idempotency"}
            if event_id in self.seen:
                self.note("duplicate", f"event {event_id} already delivered, returned stored result", source=source)
                self.proof.add("idempotency")
                return 200, {**self.seen[event_id], "duplicate": True}
            order, missing = map_order(source, payload)
            if missing:
                self.note("rejected", f"unmapped fields {missing}", source=source)
                return 422, {"error": "unmapped fields", "missing": missing}
            return self._deliver(source, event_id, order)

    def _deliver(self, source, event_id, order):
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                ref = self.erp.post(order)
            except ConnectionError as e:
                self.note("retry", f"attempt {attempt}/{MAX_ATTEMPTS} failed: {e}", order=order["order_id"])
                continue
            if attempt > 1:
                self.proof.add("retry")
            self.orders[order["order_id"]] = {**order, "source": source, "status": "synced", "erpRef": ref, "attempts": attempt}
            res = {"order_id": order["order_id"], "status": "synced", "erpRef": ref, "attempts": attempt}
            self.seen[event_id] = res
            self.note("synced", f"{order['order_id']} -> {ref} after {attempt} attempt(s)", order=order["order_id"])
            return 200, res
        self.dead.append({"event_id": event_id, "source": source, "order": order})
        self.orders[order["order_id"]] = {**order, "source": source, "status": "dead-letter", "erpRef": None, "attempts": MAX_ATTEMPTS}
        self.note("dead-letter", f"{order['order_id']} parked after {MAX_ATTEMPTS} failures", order=order["order_id"])
        self.proof.add("dead-letter")
        return 202, {"order_id": order["order_id"], "status": "dead-letter"}

    def replay_dead(self):
        with self.lock:
            done = []
            for item in list(self.dead):
                code, res = self._deliver(item["source"], item["event_id"], item["order"])
                if res["status"] == "synced":
                    self.dead.remove(item)
                    self.proof.add("replay")
                    done.append(res)
            return done

    def gates(self):
        stages = [
            ("Handoff", "Source payloads mapped to the canonical order", bool(self.orders)),
            ("Security", "Unsigned or forged webhook rejected", "signature" in self.proof),
            ("Idempotency", "Duplicate delivery returns the stored result, no second ERP order", "idempotency" in self.proof),
            ("Resilience", "Transient ERP failure retried to success", "retry" in self.proof),
            ("Recovery", "Exhausted retries parked, then replayed after the ERP recovers", {"dead-letter", "replay"} <= self.proof),
        ]
        rows = [{"stage": s, "check": c, "passed": bool(p)} for s, c, p in stages]
        return {"stages": rows, "go_live": all(r["passed"] for r in rows)}


def sample(source, n, event=None):
    ev = event or f"evt-{n}"
    if source == "storefront":
        return {"event_id": ev, "id": f"WEB-{n}", "customer": {"email": f"buyer{n}@example.com"}, "line_items": [{"sku": "CHAIR-01", "quantity": 2}], "total_price": "149.90"}
    return {"event_id": ev, "orderRef": f"OMS-{n}", "buyer": {"mail": f"buyer{n}@example.com"}, "lines": [{"item": "DESK-07", "units": 1}], "amount": 320}
