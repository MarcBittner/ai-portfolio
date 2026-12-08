from __future__ import annotations

import re
from collections import OrderedDict

from .data import FACTS

PREF = re.compile(r"\bi (?:only )?(?:want|need|prefer|like)(?: to)? ([^.?!]{3,60})", re.I)
TOPIC = {f["id"]: f["topic"] for f in FACTS if f["vis"] == "public"}
MAX_CANDIDATES = 500


class Memory:
    def __init__(self) -> None:
        self._d: OrderedDict[str, dict] = OrderedDict()

    def get(self, cid: str) -> dict:
        return self._d.get(cid, {"topics": [], "prefs": []})

    def note(self, cid: str, question: str, fact_ids: list[str]) -> None:
        m = self._d.setdefault(cid, {"topics": [], "prefs": []})
        self._d.move_to_end(cid)
        for f in fact_ids:
            if f in TOPIC and TOPIC[f] not in m["topics"]:
                m["topics"].append(TOPIC[f])
        for p in PREF.findall(question):
            p = p.strip().lower()
            if p not in m["prefs"]:
                m["prefs"].append(p)
        while len(self._d) > MAX_CANDIDATES:
            self._d.popitem(last=False)

    def reset(self, cid: str) -> None:
        self._d.pop(cid, None)


def greeting(m: dict) -> str:
    if not m["topics"] and not m["prefs"]:
        return "Hi, I'm Riley's AI twin. Ask me anything about the role, the team or what's broken."
    parts = ["Good to see you again."]
    if m["topics"]:
        parts.append("Last time we covered " + " and ".join(m["topics"][:3]) + ".")
    if m["prefs"]:
        parts.append(f"You told me you want {m['prefs'][0]}.")
    parts.append("I haven't forgotten, so let's pick up there.")
    return " ".join(parts)
