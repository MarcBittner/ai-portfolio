from __future__ import annotations

from . import data


def detect(tickets: list[dict], service: str | None, window_h: int = 72, threshold: int = 3) -> dict | None:
    if not service:
        return None
    rel = [t for t in tickets if t["service"] == service and t["type"] == "incident" and t["hours_ago"] <= window_h and t["status"] != "Resolved"]
    if len(rel) < threshold:
        return None
    reporters = sorted({t["reporter"] for t in rel})
    return {
        "service": service, "service_name": data.SERVICES[service]["name"], "incidents": [t["id"] for t in rel],
        "reporters": reporters, "window_h": window_h,
        "proposal": f"Open a Problem for {data.SERVICES[service]['name']}: {len(rel)} open incidents from {len(reporters)} people in {window_h}h.",
    }
