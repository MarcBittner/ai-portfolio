"""One live decision through the shared free LLM gateway, labelled with whichever tier answered."""

import json
import os
import urllib.error
import urllib.request

from .agent import SYSTEM, parse
from .cases import Case


def ask(case: Case, visitor: str) -> dict:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"ok": False, "message": "No live model is configured here. The recorded results above are unaffected."}
    body = {"messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": case.prompt_block()}], "max_tokens": 80}
    req = urllib.request.Request(
        base + "/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            d = json.loads(r.read())
        text, tier = d["choices"][0]["message"]["content"], d.get("x_tier", "unknown")
        label = d.get("x_label") or tier
    except urllib.error.HTTPError as e:
        busy = "The free model's visitor limit is used up. Try again later." if e.code == 429 else f"The model service answered {e.code}."
        return {"ok": False, "message": busy}
    except (OSError, ValueError, KeyError, IndexError):
        return {"ok": False, "message": "The free model did not answer in time. Try again in a minute."}
    if tier == "offline":
        return {"ok": False, "message": "No model is available right now; the gateway returned offline text."}
    answer = parse(text).get(case.id)
    if not answer:
        return {"ok": False, "tier": tier, "label": label, "message": "The model replied outside the required format, so the agent sends this one to a person."}
    return {"ok": True, "tier": tier, "label": label, "action": answer[0], "amount": answer[1], "why": answer[2]}
