from __future__ import annotations

import re
from collections import defaultdict

from . import data


def find_in_text(text: str) -> list[dict]:
    low = text.lower()
    return [a for a in data.ASSETS if a["name"].lower() in low]


def for_reporter(reporter: str) -> list[dict]:
    return [a for a in data.ASSETS if a["owner"] == reporter]


def stock() -> list[dict]:
    return [a for a in data.ASSETS if a["type"] == "laptop" and not a["owner"] and a["service"] == "endpoint"]


def audit() -> list[dict]:
    issues = []
    by_serial = defaultdict(list)
    for a in data.ASSETS:
        by_serial[a["serial"]].append(a)
        if a["owner"] and data.DIRECTORY.get(a["owner"]) == "terminated":
            issues.append({"asset": a["name"], "check": "orphaned owner", "detail": f"owner {a['owner']} is terminated",
                           "fix": "reassign or retire", "aql": f'objectType = Laptop AND Owner = "{a["owner"]}"'})
        if a["last_seen_days"] > 90:
            issues.append({"asset": a["name"], "check": "stale", "detail": f"not seen for {a['last_seen_days']} days",
                           "fix": "confirm with owner or mark lost", "aql": f'"Last seen" < now(-90d) AND Name = "{a["name"]}"'})
        if not a["service"]:
            issues.append({"asset": a["name"], "check": "no service link", "detail": "not attached to a service in the CMDB",
                           "fix": "link to a service", "aql": f'Name = "{a["name"]}" AND Service is EMPTY'})
        if not a["owner"] and a["type"] not in ("laptop",):
            issues.append({"asset": a["name"], "check": "no owner", "detail": "shared device with no responsible owner",
                           "fix": "assign an owning team", "aql": f'Name = "{a["name"]}" AND Owner is EMPTY'})
    for serial, items in by_serial.items():
        if len(items) > 1:
            issues.append({"asset": ", ".join(i["name"] for i in items), "check": "duplicate serial", "detail": f"serial {serial} appears {len(items)} times",
                           "fix": "merge or correct one record", "aql": f'Serial = "{serial}"'})
    return issues


def mentions_user(text: str) -> str | None:
    m = re.search(r"\bfor ([A-Z][a-z]+)\b", text)
    return m.group(1).lower() if m else None
