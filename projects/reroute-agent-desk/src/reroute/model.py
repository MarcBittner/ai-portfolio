"""Optional: a model words the handover note. Code rejects a note that names anything the run did not find."""
import json
import os
import re
import time
import urllib.request
from collections import deque

from .world import CONSIGNEES, PORTS, SHIPMENTS

recent: deque[float] = deque()


def check(note: str, answer: str) -> list[str]:
    """Ids, ports, consignees and numbers in the note that the checked answer does not hold."""
    def facts(text: str) -> set[str]:
        found = set(re.findall(r"SH-\d+|\b\d+\b", text))
        return found | {n for n in [*PORTS, *CONSIGNEES, *SHIPMENTS] if re.search(rf"\b{re.escape(n)}\b", text)}
    return sorted(facts(note) - facts(answer))


def chat(answer: str) -> str:
    base = os.environ.get("LLM_GATEWAY_URL", "")
    now = time.monotonic()
    while recent and now - recent[0] > 60:
        recent.popleft()
    if not base or len(recent) >= 10:
        raise OSError("no model available")
    recent.append(now)
    body = {"max_tokens": 120, "temperature": 0, "messages": [
        {"role": "system", "content": "Write a two sentence handover note for a duty officer. Use only the facts given. Add no names or numbers."},
        {"role": "user", "content": answer}]}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    req = urllib.request.Request(base.rstrip("/").removesuffix("/v1") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "user-agent": "reroute-agent-desk"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read(500_000))
    if data.get("x_tier") == "offline":
        raise OSError("no model available")
    return data["choices"][0]["message"]["content"].strip()


def note(answer: str, call=chat) -> dict:
    try:
        text = call(answer)
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return {"note": answer, "by": "code", "why": "no model answered, so this is the checked text"}
    extra = check(text, answer)
    if extra or not text:
        return {"note": answer, "by": "code", "why": f"model draft dropped, it added: {', '.join(extra) or 'nothing usable'}"}
    return {"note": text, "by": "model", "why": "every id, name and number is in the checked text"}
