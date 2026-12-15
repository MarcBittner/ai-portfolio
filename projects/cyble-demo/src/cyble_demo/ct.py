from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request

DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9-]{1,63}\.)+[a-z]{2,24}$")


def enabled() -> bool:
    return os.environ.get("CYBLE_LIVE_SCAN") == "1"


def valid_domain(d: str) -> bool:
    return bool(DOMAIN_RE.match(d)) and not d.endswith((".example", ".test", ".invalid", ".localhost"))


def subdomains(domain: str, timeout: float = 15.0) -> list[str]:
    url = "https://crt.sh/?" + urllib.parse.urlencode({"q": f"%.{domain}", "output": "json"})
    with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310
        rows = json.load(r)
    names: set[str] = set()
    for row in rows:
        for n in row.get("name_value", "").split("\n"):
            n = n.strip().lower().lstrip("*.")
            if n.endswith(domain):
                names.add(n)
    return sorted(names)
