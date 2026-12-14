"""Contract by which site data enters the platform: per-reading validation, idempotent writes, dead-letter for the rest."""

from __future__ import annotations

import json
import time

from . import data
from .repo import Scope

MAX_FUTURE = 300


def ingest(scope: Scope, batch: list[dict], now: int | None = None) -> dict:
    now = now or int(time.time())
    out = {"accepted": 0, "duplicate": 0, "rejected": 0, "reasons": {}}

    def reject(reason: str, item: dict) -> None:
        out["rejected"] += 1
        out["reasons"][reason] = out["reasons"].get(reason, 0) + 1
        scope.dead_letter(reason, json.dumps(item, default=str))

    for item in batch[:5000]:
        pid, ts, val, unit = item.get("point_id"), item.get("ts"), item.get("value"), item.get("unit")
        if not isinstance(pid, str) or not isinstance(ts, int) or isinstance(val, bool) or not isinstance(val, (int, float)):
            reject("malformed", item)
            continue
        want = scope.point_unit(pid)
        if want is None:
            reject("unknown_point", item)
        elif unit != want:
            reject(f"unit_mismatch_expected_{want}", item)
        elif ts > now + MAX_FUTURE:
            reject("timestamp_in_future", item)
        elif ts < data.T0:
            reject("timestamp_too_old", item)
        elif scope.put_reading(pid, ts, float(val), int(item.get("quality", 0))):
            out["accepted"] += 1
        else:
            out["duplicate"] += 1
    return out
