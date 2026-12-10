"""Signed webhook delivery with retries, and the hash-chained audit trail."""

from __future__ import annotations

import hashlib
import hmac
import json

SECRET = b"demo-signing-secret"
MODES = ("healthy", "slow", "outage", "old_secret")
MAX_ATTEMPTS = 4
BACKOFF = (0, 5, 30, 120)


def sign(body: str, at: int, secret: bytes = SECRET) -> str:
    return hmac.new(secret, f"{at}.{body}".encode(), hashlib.sha256).hexdigest()


def deliver(appointments: list[dict], mode: str, dedupe: bool) -> dict:
    """Simulated clock, so a given fault always produces the same log."""
    seen: set[str] = set()
    applied, attempts, dead = 0, [], []
    for n, appt in enumerate(appointments, 1):
        event_id = f"evt_{n:03d}"
        body = json.dumps({"id": event_id, "type": "appointment.updated", "appointment": appt["id"]})
        for attempt in range(1, MAX_ATTEMPTS + 1):
            at = n * 10 + sum(BACKOFF[:attempt])
            receiver_secret = b"last-years-secret" if mode == "old_secret" else SECRET
            verified = hmac.compare_digest(sign(body, at), sign(body, at, receiver_secret))
            if mode == "outage" and n <= 4 and attempt <= (4 if n <= 2 else 2):
                outcome, acked = "503 receiver down", False
            elif not verified:
                outcome, acked = "401 signature rejected", False
            elif dedupe and event_id in seen:
                outcome, acked = "200 duplicate ignored", True
            else:
                seen.add(event_id)
                applied += 1
                if mode == "slow" and attempt == 1 and n % 3 == 0:
                    outcome, acked = "timeout after the work was done", False
                else:
                    outcome, acked = "200 applied", True
            attempts.append({"event": event_id, "attempt": attempt, "at": at, "outcome": outcome})
            if acked:
                break
        else:
            dead.append(event_id)
    total = len(appointments)
    return {"events": total, "delivered": total - len(dead), "applied": applied,
            "duplicates_applied": applied - len(seen), "dead_letters": dead, "attempts": attempts}


def _digest(prev: str, entry: dict) -> str:
    return hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()


class Audit:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, app: str, business: str, action: str, result: str, scopes: list[str]) -> None:
        entry = {"seq": len(self.rows) + 1, "app": app, "business": business,
                 "action": action, "result": result, "scopes": scopes}
        prev = self.rows[-1]["hash"] if self.rows else ""
        self.rows.append({**entry, "hash": _digest(prev, entry)})

    def verify(self) -> int | None:
        """Sequence number of the first row that no longer matches its hash."""
        prev = ""
        for row in self.rows:
            entry = {k: v for k, v in row.items() if k != "hash"}
            if _digest(prev, entry) != row["hash"]:
                return row["seq"]
            prev = row["hash"]
        return None

    def health(self) -> dict:
        calls = [r for r in self.rows if r["action"].startswith("graphql")]
        bad = sum(r["result"] != "ok" for r in calls)
        return {"calls": len(calls), "refused": bad,
                "refused_rate": round(bad / len(calls), 3) if calls else 0.0}
