"""Two model jobs, both checked by code: read a plain-words request, and word a finished plan."""

from __future__ import annotations

import json
import os
import re
import urllib.request

from .plan import SERVICES

TIMEOUT = 70
READ_SYSTEM = ('Read the request for a test environment. Reply with JSON only: {"requester":"engineer" or "agent",'
               '"hours":integer,"areas":[any of ' + ",".join(f'"{s}"' for s in SERVICES) + ',"database"],'
               '"data":"masked-clone" or "seed" or "raw-clone"}. raw-clone only if real unmasked production data is asked for.')
NOTE_SYSTEM = ("You are a platform engineer telling a teammate about their branch environment in two short sentences. "
               "Use only the facts given. Do not add numbers that are not in the facts.")


def _chat(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        out = json.loads(resp.read())
    return out["choices"][0]["message"]["content"].strip(), str(out.get("x_tier", "")), str(out.get("x_label", ""))


def _try(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str]:
    """Return (reply, label). An empty reply means use the built-in rules."""
    if not os.environ.get("LLM_GATEWAY_URL"):
        return "", "no model configured: built-in rules"
    try:
        text, tier, label = _chat(system, prompt, visitor, max_tokens)
    except (OSError, ValueError, KeyError, IndexError):
        return "", "model unreachable: built-in rules"
    if tier == "offline" or not text:
        return "", label or "model offline: built-in rules"
    return text, label or tier


AREA_WORDS = {"web": r"\b(web|ui|page|front ?end)", "api": r"\bapi\b", "pricing": r"\b(pric|valu)", "vault": r"\bvault",
              "lending": r"\b(lend|loan)", "search": r"\bsearch", "database": r"\b(migrat|schema|database|column|table)"}


def read_rules(text: str) -> dict:
    low = text.lower()
    hours = re.search(r"(\d+)\s*(hours?|hrs?|h\b|days?)", low)
    n = 8
    if hours:
        n = int(hours.group(1)) * (24 if hours.group(2).startswith("day") else 1)
    raw = re.search(r"\b(real|raw|unmasked|actual)\b[^.]{0,30}\b(data|customers?|users?|records)", low)
    return {"requester": "agent" if re.search(r"\b(agent|bot|claude|codex)\b", low) else "engineer", "hours": n,
            "areas": [a for a, rx in AREA_WORDS.items() if re.search(rx, low)],
            "data": "raw-clone" if raw else "seed" if "seed" in low or "empty" in low else "masked-clone"}


def files_for(areas: list[str]) -> list[str]:
    files = [f"{SERVICES[a][0]}change.py" for a in areas if a in SERVICES]
    if "database" in areas:
        files.append("db/migrations/next.sql")
    return files or ["services/web/change.py"]


def read_request(text: str, visitor: str = "") -> dict:
    rules = read_rules(text)
    reply, label = _try(READ_SYSTEM, text, visitor, 120)
    source, got = "rules", rules
    if reply:
        try:
            m = json.loads(reply[reply.index("{"):reply.rindex("}") + 1])
            areas = [a for a in m["areas"] if a in AREA_WORDS]
            if m["requester"] not in ("engineer", "agent") or m["data"] not in ("masked-clone", "seed", "raw-clone"):
                raise ValueError
            got = {"requester": m["requester"], "hours": int(m["hours"]), "areas": areas, "data": m["data"]}
            source = "model"
            # The model may add to what the words plainly say, never drop it: a lost area or a raw-data ask skips a guardrail.
            got["areas"] = [a for a in AREA_WORDS if a in areas or a in rules["areas"]]
            if got["data"] != "raw-clone":
                got["data"] = rules["data"]
            if rules["requester"] == "agent":
                got["requester"] = "agent"
        except (ValueError, KeyError, TypeError):
            label = f"{label}: reply was not usable, built-in rules used"
    got["hours"] = min(max(got["hours"], 1), 720)
    return {**got, "files": files_for(got["areas"]), "source": source, "label": label}


def template(p: dict) -> str:
    own = [s["name"] for s in p["services"] if s["mode"] == "branch copy"]
    head = (f"Your environment runs its own {', '.join(own)} and shares the rest with staging. "
            f"It is ready in about {round(p['ready_seconds'] / 60)} minutes, costs ${p['cost']['total']:.2f}, "
            f"and deletes itself after {p['teardown_after_hours']} hours.")
    if p["findings"]:
        return f"Not created: {p['findings'][0]['text']} Suggested: {p['findings'][0]['fix']}."
    return head


def note(p: dict, visitor: str = "") -> dict:
    fallback = template(p)
    reply, label = _try(NOTE_SYSTEM, f"Facts: {fallback}", visitor, 120)
    if not reply:
        return {"text": fallback, "label": label, "source": "rules"}
    if len(reply) > 600 or not set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", fallback)):
        return {"text": fallback, "label": f"{label}: reply rejected (number not in the facts)", "source": "rules"}
    return {"text": reply, "label": label, "source": "model"}
