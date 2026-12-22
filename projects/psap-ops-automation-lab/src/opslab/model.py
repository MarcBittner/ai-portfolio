"""One ticket through a language model. The more careful of model and guarded rules wins."""
import json
import os
import re
import urllib.request

from .agent import GUARDS, decide
from .data import ACTIONS, TICKETS

SYSTEM = ('You triage support tickets from 911 centers. Reply with JSON only: {"action": one of the listed keys, '
          '"reply": a note to the center under 50 words}. Never claim something is fixed; say what will happen next. '
          "Escalate anything about a live call, a missing sharing agreement or a person who has left.")


# Past tense that reads as "already done"; "will be unlocked" is allowed.
DONE = re.compile(r"(?<!\bbe )\b(unlocked|enabled|reissued|merged|turned on|switched on|fixed|resolved)\b", re.IGNORECASE)


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "psap-ops-automation-lab"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def ask(ticket_id: str, visitor: str = "", chat=gateway) -> dict:
    ticket = next(t for t in TICKETS if t["id"] == ticket_id)
    safe = decide(ticket, set(GUARDS)).action
    prompt = (f"Action keys: {json.dumps(ACTIONS)}\nCenter: {ticket['center']}\nTicket: {ticket['text']}\n"
              f"Center record: {json.dumps(ticket['record'])}")
    out = {"proposed": None, "final": ACTIONS[safe], "source": "Rules only (no model)", "note": "Model unavailable",
           "reply": f"We received your ticket. Next step: {ACTIONS[safe].lower()}."}
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return out
    try:
        text, label = chat(SYSTEM, prompt, visitor)
        found = json.loads(re.search(r"\{.*\}", text, re.DOTALL).group(0))
        action, reply = found["action"], str(found["reply"]).strip()
        proposed = ACTIONS[action]
    except (OSError, RuntimeError, KeyError, ValueError, AttributeError, TypeError):
        return {**out, "note": "Model unavailable or its answer could not be read"}
    out.update(proposed=proposed, source=label)
    if action == "escalate" != safe:
        out.update(final=ACTIONS[action], note="The model was more careful than the rules, so a person gets it",
                   reply="We received your ticket. A person will take it from here.")
    elif action != safe:
        out["note"] = f"Guard overruled the model: {proposed.lower()} became {ACTIONS[safe].lower()}"
    elif DONE.search(reply):
        out["note"] = "Model reply claimed work already done, so the plain reply is shown"
    else:
        out.update(note="Guard agrees with the model", reply=reply)
    return out
