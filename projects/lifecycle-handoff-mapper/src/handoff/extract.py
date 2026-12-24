"""Turn a description of how work is done today into steps. The model reads; rules.classify decides."""

import json
import os
import re
import urllib.request

from pydantic import BaseModel, ValidationError

from . import rules

SYSTEM = ('Each numbered line is one step of an HR process. decision is "pay", "performance" or "hiring" only when that step itself chooses a person\'s pay, rating or employment; '
          'copying, recording or sending is "". judgment is true only when a person has to weigh someone\'s situation. '
          'Reply with JSON only, one object per line: {"steps":[{"n":1,"decision":"","judgment":false}]}')

_DECISION = {"pay": r"\b(salar\w*|pay|payroll|compensat\w*|bonus|raise|band|equity)\b",
             "performance": r"\b(performance|rating|review cycle|calibrat\w*|pip|promot\w*)\b",
             "hiring": r"\b(hire|hiring|offer stands|rescind\w*|reject\w*|terminat\w*|dismiss\w*)\b|whether to (hire|extend|withdraw)"}
_JUDGMENT = r"\b(medical|disabilit\w*|accommodat\w*|dispute\w*|complaint\w*|exception\w*|flagged|adverse|grievance|investigat\w*|decide|decides|judg\w*)\b"
_FINAL = r"\b(send|sends|email|emails|submit|submits|order|orders|delete|deletes|revoke|revokes|notify|notifies)\b"
_SYSTEMS = ("HRIS", "ATS", "Slack", "payroll", "ticket", "spreadsheet", "email", "calendar", "Okta", "vendor", "form")


class Flags(BaseModel):
    n: int
    decision: str = ""
    judgment: bool = False


def keywords(line: str) -> dict:
    low = line.lower()
    source = "spreadsheet" if "spreadsheet" in low or "sheet" in low else "email" if re.search(r"\b(by|from) (e-?mail|slack|chat)\b", low) else "api"
    return {"name": line.strip(" .-*0123456789)")[:200], "system": next((s for s in _SYSTEMS if s.lower() in low), "unknown"),
            "decision": next((k for k, p in _DECISION.items() if re.search(p, low)), ""), "judgment": bool(re.search(_JUDGMENT, low)),
            "reversible": not re.search(_FINAL, low), "source": source}


def split(text: str) -> list[str]:
    parts = re.split(r"\n+|(?<=[.;])\s+|\bthen\b", text)
    return [p.strip() for p in parts if len(p.strip(" .-*0123456789)")) >= 3][:12]


def merge(model: Flags, line: str) -> dict:
    """The stricter of the two readings wins, so the model can add caution and not remove it."""
    k = keywords(line)
    added = []
    if not k["decision"] and model.decision in _DECISION:
        k["decision"] = model.decision
        added.append("decision")
    if not k["judgment"] and model.judgment:
        k["judgment"] = True
        added.append("judgment")
    return {**k, "added_by_model": added}


def _ask(lines: list[str]) -> tuple[list[Flags], str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise RuntimeError("no model configured")
    text = "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1))
    req = urllib.request.Request(base + "/v1/chat/completions", headers={"content-type": "application/json"},
                                 data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}], "max_tokens": 40 + 30 * len(lines)}).encode())
    with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "60"))) as r:
        d = json.loads(r.read())
    if d.get("x_tier") == "offline":
        raise RuntimeError("model offline")
    raw = d["choices"][0]["message"]["content"]
    flags = [Flags.model_validate(f) for f in json.loads(raw[raw.index("{"): raw.rindex("}") + 1])["steps"]]
    return flags, d.get("model") or d.get("x_tier", "model")


def extract(text: str) -> dict:
    lines = split(text)
    reader, found = "keyword reader (no model answered)", None
    try:
        flags, model = _ask(lines)
        # A reply that skips or invents a line is discarded whole.
        if sorted(f.n for f in flags) == list(range(1, len(lines) + 1)):
            found = [merge(f, lines[f.n - 1]) for f in sorted(flags, key=lambda f: f.n)]
            reader = f"model {model} and the keyword reader"
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, IndexError, ValidationError):
        pass
    if found is None:
        found = [keywords(line) for line in lines]
    out = []
    for s in found:
        verdict, why = rules.classify(s)
        out.append({**s, "verdict": verdict, "label": rules.LABELS[verdict], "why": why})
    return {"reader": reader, "steps": out}
