"""Turn call notes into a demo plan. A model proposes; code keeps only what exists in the library and checks every number."""

from __future__ import annotations

import json
import os
import re
import urllib.request

from .env import PURPOSES
from .library import SCENARIOS

TIMEOUT = 60
MATCH = {
    "shared-nodes": r"tenant cluster|multi.?tenan|each team|own cluster|cluster sprawl|too many clusters|crd conflict",
    "private-nodes": r"dedicated node|private node|regulated|compliance|bank|health|hipaa|pci|share a kernel|hard isolation",
    "auto-nodes": r"auto.?scal|scale up|scale down|idle node|burst|peak|overnight",
    "runtime-isolation": r"privileged|container escape|escape|sandbox|untrusted|runtime|docker.in.docker",
    "bare-metal": r"bare.?metal|redfish|pxe|rack|physical server|metal3|ironic",
    "multi-cluster-sso": r"\bsso\b|single sign|oidc|okta|who has access|rbac|many regions|several clusters|one console|audit",
    "gitops-golden-path": r"argo|gitops|pull request|self.?serv|developer portal|ticket|golden path|preview env",
    "gpu-inference": r"\bgpus?\b|nvidia|inference|cuda|\bmig\b|model serving|llm",
}
PICK_SYSTEM = ('You help a solutions engineer prepare a product demo. Reply with JSON only: {"scenarios":[up to 3 ids],'
               '"opening":"two sentences that open the demo with the customer\'s problem, no numbers"}. Allowed ids: '
               + ", ".join(f"{s.id} ({s.title})" for s in SCENARIOS.values()))


def pick_rules(text: str) -> list[str]:
    low = text.lower()
    hits = {sid: len(re.findall(rx, low)) for sid, rx in MATCH.items()}
    return [sid for sid, n in sorted(hits.items(), key=lambda kv: -kv[1]) if n][:3]


def purpose_rules(text: str) -> str:
    low = text.lower()
    if re.search(r"interview|candidate", low):
        return "interview"
    if re.search(r"booth|webinar|keynote|conference", low):
        return "booth"
    if re.search(r"new hire|onboard|practi|learn", low):
        return "practice"
    return "customer-call"


def hours_rules(text: str, purpose: str) -> int:
    m = re.search(r"(\d+)\s*(hours?|hrs?|days?)\b", text.lower())
    if not m:
        return min(4, PURPOSES[purpose]["max_hours"])
    return min(720, max(1, int(m.group(1)) * (24 if m.group(2).startswith("day") else 1)))


def _chat(prompt: str, visitor: str) -> tuple[str, str]:
    """Return (reply, label). An empty reply means use the built-in rules."""
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return "", "no model configured: built-in rules"
    body = {"messages": [{"role": "system", "content": PICK_SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 200}
    req = urllib.request.Request(base.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            out = json.loads(resp.read())
        text, tier = out["choices"][0]["message"]["content"].strip(), str(out.get("x_tier", ""))
        label = str(out.get("x_label", "")) or tier
    except (OSError, ValueError, KeyError, IndexError):
        return "", "model unreachable: built-in rules"
    if tier == "offline" or not text:
        return "", label or "model offline: built-in rules"
    return text, label


def prepare(text: str, visitor: str = "", use_model: bool = True) -> dict:
    ids = pick_rules(text)
    purpose = purpose_rules(text)
    reply, label = _chat(text, visitor) if use_model else ("", "built-in rules")
    opening, source, dropped = "", "rules", []
    if reply:
        try:
            m = json.loads(reply[reply.index("{"):reply.rindex("}") + 1])
            proposed = [str(i) for i in m.get("scenarios", [])]
            dropped = [i for i in proposed if i not in SCENARIOS]
            known = [i for i in proposed if i in SCENARIOS]
            # Rule matches come first: the model may add a scenario, never remove one the notes plainly ask for.
            ids = list(dict.fromkeys(ids + known))[:3]
            words = str(m.get("opening", "")).strip()
            if words and len(words) <= 400 and not re.search(r"\d", words):
                opening, source = words, "model"
            else:
                label += ": opening rejected (empty, too long or contains a number)"
        except (ValueError, KeyError, TypeError, AttributeError):
            label += ": reply was not usable, built-in rules used"
    if not ids:
        return {"matched": False, "label": label,
                "message": "Nothing in the library matches these notes. Not guessing: add a scenario or pick one by hand."}
    if not opening:
        opening = f"You told us this: {SCENARIOS[ids[0]].pain[0].lower() + SCENARIOS[ids[0]].pain[1:]} Let me show you what changes."
    return {"matched": True, "scenarios": ids, "purpose": purpose, "hours": hours_rules(text, purpose), "opening": opening,
            "source": source, "label": label, "dropped": dropped,
            "review": "Draft. A person reads the opening and the script before a customer sees them."}
