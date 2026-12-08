"""Turn a plain-English what-if into a Scenario. Code clamps whatever the model returns."""

import json
import re

from . import llm
from .catalog import VENDORS
from .sim import Scenario

SYSTEM = (
    "Turn the text into a load test. Reply with one JSON object and nothing else. Keys, each only "
    "if the text states it: surge (traffic multiple), agent_share (fraction 0 to 1), outage_vendor "
    "(one of " + ", ".join(VENDORS) + "), outage_minute (when it starts), outage_minutes (how "
    'long). Example text: "4x and elm fails at minute 5 for 8 minutes". Example reply: '
    '{"surge": 4, "outage_vendor": "elm", "outage_minute": 5, "outage_minutes": 8}'
)


def clamp(data: dict) -> Scenario:
    def num(key, low, high, default):
        v = data.get(key)
        ok = isinstance(v, int | float) and not isinstance(v, bool)
        return min(high, max(low, v)) if ok else default

    d = Scenario()
    vendor = data.get("outage_vendor")
    return Scenario(
        surge=float(num("surge", 1, 15, d.surge)),
        agent_share=float(num("agent_share", 0.05, 0.8, d.agent_share)),
        outage_vendor=vendor if vendor in VENDORS else "",
        outage_minute=int(num("outage_minute", 0, 59, d.outage_minute)),
        outage_minutes=int(num("outage_minutes", 1, 60, d.outage_minutes)),
    )


def rules_parse(text: str) -> Scenario:
    t = text.lower()
    data: dict = {}
    if m := re.search(r"(\d+(?:\.\d+)?)\s*(?:x\b|times)", t):
        data["surge"] = float(m.group(1))
    if m := re.search(r"agents?\D{0,30}?(\d+)\s*%|(\d+)\s*%\D{0,20}?agent", t):
        data["agent_share"] = int(m.group(1) or m.group(2)) / 100
    if re.search(r"down|outage|fail|offline|dies", t):
        data["outage_vendor"] = next((v for v in VENDORS if v in t), "")
    if m := re.search(r"(?:at|from) minute (\d+)", t):
        data["outage_minute"] = int(m.group(1))
    if m := re.search(r"for (\d+) min", t):
        data["outage_minutes"] = int(m.group(1))
    return clamp(data)


def parse(text: str, use_model: bool, visitor: str = "") -> dict:
    note = ""
    if use_model:
        reply = llm.chat(SYSTEM, text[:300], max_tokens=90, visitor=visitor)
        if reply is None:
            note = "The model gateway did not answer; the keyword parser was used."
        else:
            match = re.search(r"\{.*\}", reply.text, re.S)
            try:
                data = json.loads(match.group(0)) if match else None
            except ValueError:
                data = None
            if isinstance(data, dict):
                if "agent" not in text.lower():
                    data.pop("agent_share", None)
                scenario = clamp(data)
                ruled = rules_parse(text)
                # a vendor the text never names is an invention
                if scenario.outage_vendor and scenario.outage_vendor not in text.lower():
                    note = f"Dropped {scenario.outage_vendor}: the text does not name that vendor. "
                    scenario = clamp({**data, "outage_vendor": ""})
                differs = [k for k in ("surge", "outage_vendor")
                           if getattr(scenario, k) != getattr(ruled, k)]
                if differs:
                    note += ("Check these fields, the keyword parser read them differently: "
                            + ", ".join(differs))
                return {"scenario": scenario, "source": "model", "tier": reply.tier,
                        "label": reply.label, "note": note}
            note = "The model reply was not JSON; the keyword parser was used."
    return {"scenario": rules_parse(text), "source": "rules", "tier": "offline",
            "label": "keyword parser (no model)", "note": note}
