"""Sandbox order API: request signing, verification, idempotency and webhook delivery."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
import time

from .data import DEADLINES, ETA_DAYS, EXPEDITE_FEE, PARTNERS, PRICES, SCHEMA, SERVICE_FEE

TOLERANCE_S = 300
BACKOFF_S = [0, 30, 120, 600]
EVENTS = ["order.accepted", "filing.submitted", "filing.approved"]


class Refused(Exception):
    def __init__(self, status: int, code: str, detail: str):
        super().__init__(detail)
        self.status, self.code, self.detail = status, code, detail


def sign(secret: str, ts: int, method: str, path: str, body: str) -> str:
    mac = hmac.new(secret.encode(), f"{ts}.{method}.{path}.{body}".encode(), hashlib.sha256)
    return f"t={ts},v1={mac.hexdigest()}"


def verify(secret: str, header: str, method: str, path: str, body: str, now: int) -> str:
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        ts = int(parts["t"])
        given = parts["v1"]
    except (ValueError, KeyError):
        raise Refused(401, "bad_signature_header", "expected t=<unix>,v1=<hex>") from None
    want = sign(secret, ts, method, path, body).split("v1=")[1]
    if not hmac.compare_digest(want.encode(), given.encode()):
        raise Refused(401, "signature_mismatch", "body, path or secret differs from what was signed")
    if abs(now - ts) > TOLERANCE_S:
        raise Refused(401, "stale_timestamp", f"signed {abs(now - ts)} s ago, limit {TOLERANCE_S} s")
    return given


def partner_by_key(key_id: str) -> tuple[str, dict]:
    for pid, p in PARTNERS.items():
        if p["key_id"] == key_id:
            return pid, p
    raise Refused(401, "unknown_key", "no partner has this key id")


def validate_order(body: str) -> dict:
    try:
        data = json.loads(body)
    except ValueError:
        raise Refused(422, "invalid_json", "body is not JSON") from None
    if not isinstance(data, dict):
        raise Refused(422, "invalid_json", "body must be an object")
    spec = SCHEMA["request"]
    unknown = sorted(set(data) - set(spec))
    if unknown:
        raise Refused(422, "unknown_field", f"not in the contract: {', '.join(unknown)}")
    for name, rule in spec.items():
        if name not in data:
            if rule["required"]:
                raise Refused(422, "missing_field", f"{name} is required")
            continue
        kind, value = rule["type"], data[name]
        ok = (
            value in kind
            if isinstance(kind, list)
            else isinstance(value, bool if kind == "boolean" else str)
        )
        if not ok:
            raise Refused(422, "wrong_type", f"{name} must be {kind}")
    if not re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", data["contact_email"]):
        raise Refused(422, "wrong_format", "contact_email is not an email address")
    if (data["entity_type"], data["state"]) not in PRICES:
        raise Refused(422, "unsupported_state", "sandbox files in TX, FL, DE and OR")
    return data


def quote(entity_type: str, state: str, expedite: bool = False) -> dict:
    if (entity_type, state) not in PRICES:
        raise Refused(422, "unsupported_state", "sandbox files in TX, FL, DE and OR")
    fee = PRICES[(entity_type, state)]
    total = fee + SERVICE_FEE + (EXPEDITE_FEE if expedite else 0)
    eta = ETA_DAYS[state] // 2 if expedite else ETA_DAYS[state]
    return {"state": state, "entity_type": entity_type, "state_fee_cents": fee,
            "total_cents": total, "filing_eta_days": eta}


class Store:
    """One visitor's sandbox. In memory only."""

    def __init__(self) -> None:
        self.orders: dict[str, dict] = {}
        self.idem: dict[tuple[str, str], tuple[str, str]] = {}
        self.seen: set[str] = set()
        self.requests: list[dict] = []

    def create_order(self, pid: str, data: dict) -> dict:
        q = quote(data["entity_type"], data["state"], data.get("expedite", False))
        oid = f"ord_{pid[:3]}_{len(self.orders) + 1:04d}"
        order = {
            "order_id": oid, "partner": pid, "status": "accepted", "state": data["state"],
            "business_name": data["business_name"], "total_cents": q["total_cents"],
            "filing_eta_days": q["filing_eta_days"], "annual_report_due": DEADLINES[data["state"]],
        }
        self.orders[oid] = order
        return order

    def post_order(self, headers: dict, body: str, now: int | None = None) -> tuple[int, dict]:
        now = int(time.time()) if now is None else now
        try:
            pid, partner = partner_by_key(headers.get("x-key-id", ""))
            sig = verify(partner["secret"], headers.get("x-signature", ""), "POST", "/v1/orders", body, now)
            if sig in self.seen:
                raise Refused(409, "replayed_request", "this exact signed request was already used")
            if "orders:write" not in partner["scopes"]:
                raise Refused(403, "missing_scope", f"{partner['name']} has no orders:write")
            key = headers.get("idempotency-key", "")
            if not key:
                raise Refused(400, "missing_idempotency_key", "send Idempotency-Key on every write")
            digest = hashlib.sha256(body.encode()).hexdigest()
            prior = self.idem.get((pid, key))
            if prior and prior[0] != digest:
                raise Refused(409, "idempotency_conflict", "key was used with a different body")
            data = validate_order(body)
            self.seen.add(sig)
            if prior:
                out = (200, {**self.orders[prior[1]], "idempotent_replay": True})
            else:
                order = self.create_order(pid, data)
                self.idem[(pid, key)] = (digest, order["order_id"])
                out = (201, order)
        except Refused as e:
            out = (e.status, {"error": e.code, "detail": e.detail})
        code = out[1].get("error") or ("replayed_result" if out[0] == 200 else "created")
        self.requests.append({"status": out[0], "code": code})
        del self.requests[:-100]
        return out


def deliver(mode: str, dedupe: bool, orders: int = 40) -> dict:
    """Deliver three events per order to a receiver with a chosen fault, on a simulated clock."""
    attempts: list[dict] = []
    latencies: list[float] = []
    applied: dict[str, int] = {}
    dead = 0
    for i in range(orders):
        for name in EVENTS:
            eid = f"evt_{i:03d}_{name.split('.')[1]}"
            delivered = False
            for n, wait in enumerate(BACKOFF_S):
                result = "200"
                side_effect = True
                if mode == "flaky" and n == 0 and i % 5 == 0:
                    result, side_effect = "503", False
                elif mode == "slow" and n == 0 and i % 4 == 0 and not dedupe:
                    result = "timeout"
                elif mode == "stale_secret":
                    result, side_effect = "401", False
                if side_effect and not (dedupe and eid in applied):
                    applied[eid] = applied.get(eid, 0) + 1
                attempts.append({"event": eid, "attempt": n + 1, "at_s": wait, "result": result})
                if result == "200":
                    latencies.append(wait + 0.4)
                    delivered = True
                    break
            dead += not delivered
    total = orders * len(EVENTS)
    first_ok = sum(1 for a in attempts if a["attempt"] == 1 and a["result"] == "200")
    p95 = sorted(latencies)[math.ceil(len(latencies) * 0.95) - 1] if latencies else None
    duplicates = sum(c - 1 for c in applied.values())
    slo = [
        {"name": "delivered within retry window", "target": "99.9%",
         "actual": f"{100 * (total - dead) / total:.1f}%", "ok": (total - dead) / total >= 0.999},
        {"name": "p95 time to deliver", "target": "under 60 s",
         "actual": "never" if p95 is None else f"{p95:.1f} s", "ok": p95 is not None and p95 < 60},
        {"name": "first attempt success", "target": "95%",
         "actual": f"{100 * first_ok / total:.1f}%", "ok": first_ok / total >= 0.95},
        {"name": "duplicate side effects at partner", "target": "0",
         "actual": str(duplicates), "ok": duplicates == 0},
    ]
    return {
        "mode": mode, "dedupe": dedupe, "events": total, "dead_lettered": dead,
        "duplicates": duplicates, "slo": slo, "healthy": all(s["ok"] for s in slo),
        "sample": [a for a in attempts if a["attempt"] > 1][:8] or attempts[:5],
    }
