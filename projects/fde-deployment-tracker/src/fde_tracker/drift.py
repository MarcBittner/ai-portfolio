"""Compare what was agreed with what is deployed and what has been said since."""
from __future__ import annotations

from typing import Any

from .data import AS_OF
from .extract import extract_rules
from .integrate import build_artifact


def detect(customer: dict[str, Any]) -> list[dict[str, Any]]:
    items = extract_rules(customer["notes"])
    out = []
    for it in items:
        if it["tag"] not in customer["baseline"] and it["kind"] != "context":
            out.append({"type": "scope", "severity": "medium", "sources": [it["source"]],
                        "detail": f"'{it['tag']}' was raised on {it['date']} and is not in the kickoff plan",
                        "quote": it["quote"]})
    done = set(customer["done"])
    seen: set[tuple[str, str]] = set()
    for it in items:
        key = (it["source"], it["due"] or "")
        if it["kind"] == "commitment" and it["due"] and it["due"] < AS_OF and it["id"] not in done \
                and key not in seen:
            seen.add(key)
            out.append({"type": "overdue", "severity": "high", "sources": [it["source"]],
                        "detail": f"commitment due {it['due']} is not marked done ({it['owner']})",
                        "quote": it["quote"]})
    want, have = build_artifact(customer), customer["deployed"]
    if want["region"] != have["region"] and any(i["tag"] == "data_residency" for i in items):
        src = next(i["source"] for i in items if i["tag"] == "data_residency")
        out.append({"type": "config", "severity": "high", "sources": [src],
                    "detail": f"region deployed {have['region']}, requirement implies {want['region']}", "quote": ""})
    for path in set(want["mask"]) - set(have["mask"]):
        if any(i["tag"] == "pii" for i in items):
            src = next(i["source"] for i in items if i["tag"] == "pii")
            out.append({"type": "config", "severity": "high", "sources": [src],
                        "detail": f"'{path}' should be masked and is not in the deployed config", "quote": ""})
    if want["auth"]["method"] != have["auth"]:
        out.append({"type": "config", "severity": "medium", "sources": [],
                    "detail": f"auth deployed {have['auth']}, plan says {want['auth']['method']}", "quote": ""})
    return out
