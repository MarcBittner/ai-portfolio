"""Queue consumer: at-least-once delivery means idempotent by alarm id; bad bodies go to a dead-letter list."""

from __future__ import annotations

import json
from typing import Any

from .data import SITES, TYPES

MAX_LINES = 500


def ingest(messages: list[str]) -> dict[str, Any]:
    seen: dict[str, dict] = {}
    dead: list[dict] = []
    dupes = 0
    for raw in messages[:MAX_LINES]:
        try:
            m = json.loads(raw)
            if not isinstance(m, dict):
                raise ValueError("body is not an object")
            missing = [k for k in ("id", "t", "site", "equip", "type") if k not in m]
            if missing:
                raise ValueError("missing " + ",".join(missing))
            if m["site"] not in SITES:
                raise ValueError(f"unknown site {m['site']}")
            if m["equip"] not in SITES[m["site"]]["topo"]:
                raise ValueError(f"unknown equipment {m['equip']}")
            if m["type"] not in TYPES:
                raise ValueError(f"unknown alarm type {m['type']}")
            if not isinstance(m["t"], int | float) or isinstance(m["t"], bool):
                raise ValueError("t must be a number")
        except (ValueError, TypeError) as e:
            dead.append({"body": str(raw)[:120], "reason": str(e)})
            continue
        if str(m["id"]) in seen:
            dupes += 1
            continue
        seen[str(m["id"])] = {k: m[k] for k in ("id", "t", "site", "equip", "type")} | {"id": str(m["id"])}
    alarms = sorted(seen.values(), key=lambda a: (a["t"], a["id"]))
    return {"received": min(len(messages), MAX_LINES), "duplicates": dupes, "dead_letter": dead, "alarms": alarms}
