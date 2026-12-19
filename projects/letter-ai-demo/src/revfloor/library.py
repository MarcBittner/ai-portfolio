"""Library search and the tailored-draft writer with a sentence-level source check."""

from __future__ import annotations

import re

from .data import LIBRARY, Deal

_TOKEN = re.compile(r"[a-z0-9]+")


def search(q: str, type_: str, status: str) -> list[dict]:
    terms = _TOKEN.findall(q.lower())
    out = []
    for a in LIBRARY:
        if type_ and a["type"] != type_:
            continue
        if status and a["status"] != status:
            continue
        if terms:
            hay = f'{a["title"]} {a["product"]} {a["owner"]}'.lower()
            if not all(t in hay for t in terms):
                continue
        out.append({k: a[k] for k in ("id", "title", "type", "product", "status", "updated_days", "owner")})
    return out


def draft_sentences(asset: dict, deal: Deal, embellish: bool) -> list[dict]:
    champ = next((c for c in deal.contacts if c.role == "Champion"), deal.contacts[0])
    first = champ.name.split()[0]
    f = asset["facts"]
    s = [
        {"text": f"Hi {first},", "source": None, "kind": "greeting"},
        {"text": f"Ahead of our next conversation about {deal.account}, here is what we have seen on {asset['theme']}.", "source": None, "kind": "framing"},
        {"text": f[0], "source": "f1", "kind": "claim"},
        {"text": f[1], "source": "f2", "kind": "claim"},
        {"text": f[2], "source": "f3", "kind": "claim"},
    ]
    if embellish:
        s.insert(3, {"text": "Teams like yours see a 3x return inside the first month.", "source": None, "kind": "claim"})
    s.append({"text": "Would a thirty-minute working session this week be useful?", "source": None, "kind": "ask"})
    s.append({"text": "Best, Jordan", "source": None, "kind": "signoff"})
    return s


def check_sentences(asset: dict, sentences: list[dict]) -> list[dict]:
    """A claim sentence is supported only when it quotes one of the asset's own facts."""
    facts = {f"f{i + 1}": t for i, t in enumerate(asset["facts"])}
    out = []
    for x in sentences:
        ok = True
        if x["kind"] == "claim":
            ok = x["source"] in facts and facts[x["source"]] == x["text"]
        out.append({**x, "status": "ok" if ok else "unsupported"})
    return out
