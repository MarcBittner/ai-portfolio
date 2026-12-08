"""Findings to work orders, with a human gate and a delivery that survives retries.
Propose per asset; deliver only what a named reviewer approved; sign the body (HMAC-SHA256);
send with an idempotency key so a retry or a second click never makes a duplicate."""

from __future__ import annotations

import hashlib
import hmac
import json

from pilotdesk.data import CLASSES

SECRET = b"demo-shared-secret"
PRIORITY = {"high": 1, "medium": 2, "low": 3}
MAX_ATTEMPTS = 3
BACKOFF_S = (1, 2, 4)


def sign(body: bytes, secret: bytes = SECRET) -> str:
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def propose(cleaned: dict, threshold: float) -> dict:
    by_asset: dict[str, list] = {}
    held = []
    for d in cleaned["detections"]:
        if d["conf"] < threshold:
            continue
        img = cleaned["images"].get(d["image_id"])
        if img is None:
            continue
        if img["asset_id"] is None:
            held.append({"image_id": d["image_id"], "cls": d["cls"], "asset_ref": img["asset_ref"],
                         "reason": "asset not in the GIS register"})
            continue
        by_asset.setdefault(img["asset_id"], []).append((d, img))
    orders = []
    for aid, rows in by_asset.items():
        rows.sort(key=lambda r: r[0]["image_id"])
        sev = min(PRIORITY[CLASSES[d["cls"]]["severity"]] for d, _ in rows)
        findings = [{"image_id": d["image_id"], "class": d["cls"], "confidence": d["conf"],
                     "gps_review": img["gps_review"]} for d, img in rows]
        key = hashlib.sha256((aid + "|" + ",".join(f["image_id"] + f["class"] for f in findings)).encode()).hexdigest()[:16]
        orders.append({"id": f"WO-{key[:6]}", "idempotency_key": key, "asset_id": aid, "priority": sev,
                       "summary": "; ".join(sorted({CLASSES[f["class"]]["label"] for f in findings})),
                       "findings": findings, "needs_gps_review": any(f["gps_review"] for f in findings)})
    orders.sort(key=lambda o: (o["priority"], o["asset_id"]))
    return {"orders": orders, "held": held}


class SimulatedAssetSystem:
    """Stands in for the customer's work-order API: verifies the signature, dedupes on the
    idempotency key, and can answer 503 once for chosen orders to exercise the retry path."""

    def __init__(self, fail_once: set[str] | None = None, secret: bytes = SECRET):
        self.fail_once, self.secret = set(fail_once or ()), secret
        self.created: dict[str, dict] = {}

    def receive(self, body: bytes, signature: str, key: str) -> tuple[int, dict]:
        if not hmac.compare_digest(signature, sign(body, self.secret)):
            return 401, {"error": "signature does not match body"}
        if key in self.fail_once:
            self.fail_once.discard(key)
            return 503, {"error": "temporarily unavailable"}
        if key in self.created:
            return 200, {"duplicate": True, "work_order": self.created[key]["externalId"]}
        self.created[key] = json.loads(body)
        return 201, {"duplicate": False, "work_order": self.created[key]["externalId"]}


def _body(order: dict) -> bytes:
    return json.dumps({"externalId": order["id"], "asset": order["asset_id"], "priority": order["priority"],
                       "description": order["summary"], "findings": order["findings"]},
                      sort_keys=True, separators=(",", ":")).encode()


def deliver(orders: list[dict], approved: list[str], system: SimulatedAssetSystem, tamper: bool = False) -> list[dict]:
    log = []
    for o in orders:
        if o["id"] not in approved:
            log.append({"order": o["id"], "status": "not sent", "attempts": [],
                        "note": "no reviewer approval, nothing leaves the system"})
            continue
        body = _body(o)
        sig = sign(body)
        sent = body.replace(b'"priority":', b'"priority": ', 1) if tamper else body
        attempts = []
        for n in range(MAX_ATTEMPTS):
            code, resp = system.receive(sent, sig, o["idempotency_key"])
            attempts.append({"attempt": n + 1, "http": code, "response": resp,
                             "wait_before_s": 0 if n == 0 else BACKOFF_S[n - 1]})
            if code != 503:
                break
        last = attempts[-1]
        status = ("duplicate suppressed" if last["response"].get("duplicate") else "created") if last["http"] in (200, 201) \
            else ("rejected: bad signature" if last["http"] == 401 else "queued for retry: still failing")
        log.append({"order": o["id"], "status": status, "attempts": attempts, "note": ""})
    return log
