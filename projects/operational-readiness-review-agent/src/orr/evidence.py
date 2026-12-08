"""Every evidence id in a conclusion resolves to the dossier fragment, postmortem or tool result behind it."""

from __future__ import annotations

from orr.data import POSTMORTEMS, SERVICES


def resolve(eid: str):
    if eid.startswith("PM-"):
        return next((p for p in POSTMORTEMS if p["id"] == eid), None)
    sid, _, path = eid.partition("/")
    node = SERVICES.get(sid)
    for part in [p for p in path.split("/") if p]:
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node if path else None
