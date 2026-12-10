"""A detection written as code, replayed over every case."""
from __future__ import annotations

import inspect
from datetime import datetime

from . import world
from .investigate import explained, logs

RECON = {"sts:GetCallerIdentity", "iam:ListRoles", "sts:AssumeRole", "secrets.list", "secrets.get"}


def unfamiliar_identity_probe(event: dict, history: list[dict]) -> bool:
    """A credential asks who it is, what it can become or what secrets exist, from a network nothing vouches for."""
    return event["action"] in RECON and not explained(event, history)


def minutes_between(a: str, b: str) -> int:
    fmt = "%Y %m-%d %H:%M"
    return int((datetime.strptime(f"2026 {b}", fmt) - datetime.strptime(f"2026 {a}", fmt)).total_seconds() // 60)


def replay() -> list[dict]:
    rows = []
    for key, case in world.CASES.items():
        events = logs(key)
        hit = next((e for e in events if unfamiliar_identity_probe(e, events)), None)
        should = case["verdict"] != "benign"
        rows.append({"case": key, "name": case["name"], "fired": hit["t"] if hit else None, "event": hit["id"] if hit else None,
                     "alert": case["alert"]["t"], "earlier_minutes": minutes_between(hit["t"], case["alert"]["t"]) if hit else None,
                     "correct": bool(hit) == should})
    return rows


def source() -> str:
    return inspect.getsource(unfamiliar_identity_probe)
