"""An autonomous agent asks the platform for something in plain language. The model proposes a
structured call; code validates it and decides against the tenant's plan entitlements."""
from __future__ import annotations

import json
import re

from usage_recon import billing, llm
from usage_recon.data import EXCEPTIONS, PEAKS, PLANS, TENANTS

ACTIONS = {"create_control_planes", "enable_sso", "enable_private_marketplace"}
SYSTEM = ('Convert the request into one JSON object and nothing else: {"action": one of create_control_planes, '
          'enable_sso, enable_private_marketplace, other; "count": integer}. Use "other" for anything else, '
          'including deleting or rebuilding.')


def parse_rules(text: str) -> dict:
    t = text.lower()
    if any(w in t for w in ("delete", "destroy", "rebuild", "remove")):
        return {"action": "other", "count": 0}
    if "single sign-on" in t or "sso" in t:
        return {"action": "enable_sso", "count": 0}
    if "marketplace" in t:
        return {"action": "enable_private_marketplace", "count": 0}
    m = re.search(r"\b(\d+)\s+(?:more\s+|new\s+)?control planes?", t)
    if m and "create" in t:
        return {"action": "create_control_planes", "count": int(m.group(1))}
    return {"action": "other", "count": 0}


def valid_intent(d: object) -> dict | None:
    if not isinstance(d, dict) or d.get("action") not in ACTIONS | {"other"}:
        return None
    c = d.get("count", 0)
    if isinstance(c, bool) or not isinstance(c, int) or not 0 <= c <= 50:
        return None
    if d["action"] == "create_control_planes" and c < 1:
        return None
    return {"action": d["action"], "count": c}


def propose(text: str, visitor: str = "", model: bool = True) -> dict:
    rules = parse_rules(text)
    if not model:
        return {**rules, "source": "rules", "tier": "offline", "label": "keyword rules (model off)"}
    out = llm.chat(SYSTEM, text, json.dumps(rules), visitor, max_tokens=40)
    m = re.search(r"\{.*?\}", out["text"], re.S)
    try:
        intent = valid_intent(json.loads(m.group(0))) if m else None
    except ValueError:
        intent = None
    if out["tier"] == "offline" or not intent:
        why = out["label"] if out["tier"] == "offline" else "model reply was not a valid call"
        return {**rules, "source": "rules", "tier": "offline", "label": f"keyword rules ({why})"}
    return {**intent, "source": "model", "tier": out["tier"], "label": out["label"]}


def decide(tenant: str, intent: dict) -> dict:
    plan = billing.segments(tenant)[-1][0]
    p = PLANS[plan]
    cur = PEAKS[tenant][1]
    a, n = intent["action"], intent["count"]
    upgrade = PLANS["business"]["base"] - p["base"]
    up = f"Business adds {billing.dollars(upgrade)} a month in base fee."
    ex = EXCEPTIONS.get(tenant)
    if a == "other":
        return {"decision": "needs_human", "reason": "not an action an agent may take on its own: a person must approve it"}
    if a == "create_control_planes":
        limit = p["max_cp"]
        if cur + n > limit:
            tail = f" {up}" if plan != "business" else ""
            note = f" (exception {ex['ref']} expired {ex['until']})" if ex else ""
            return {"decision": "deny", "reason": f"{TENANTS[tenant]['name']} has {cur} control planes and {n} more makes {cur + n}; "
                    f"{plan} allows {limit}{note}.{tail}"}
        return {"decision": "allow", "reason": f"{cur} + {n} = {cur + n}, within the {limit} that {plan} allows"}
    key = "sso" if a == "enable_sso" else "private_marketplace"
    if not p[key]:
        return {"decision": "deny", "reason": f"{plan} does not include {key.replace('_', ' ')}. {up}"}
    return {"decision": "allow", "reason": f"{plan} includes {key.replace('_', ' ')}"}
