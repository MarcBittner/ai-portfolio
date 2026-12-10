"""Turn a plain-English request into a tenant spec. A model proposes; every field is checked against the text and limits."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

REGIONS = ("westus2", "eastus2", "centralus", "westeurope")
NOT_NAMES = {
    "new", "our", "the", "this", "product", "and", "for", "today", "with", "is", "needs", "wants", "has", "will", "are", "can",
    "on", "we",
}
BEFORE_NOUN = r"\b([a-z][a-z0-9-]{2,30})\s+(?:team|squad)\b"
AFTER_NOUN = r"\b(?:team|squad)\s+(?:called\s+|named\s+)?([a-z][a-z0-9-]{2,30})"
SYSTEM = (
    "Read a request for a new cloud tenant. Reply with one JSON object only, keys: team (short slug), owner (email or empty), "
    "environment (dev|test|prod), cpu (integer cores), cloud_budget (monthly USD integer), token_budget (monthly AI tokens in "
    "millions, integer), handles_phi (true|false). Use null for anything the request does not say."
)
MAX_TOKENS = 160


@dataclass
class Spec:
    team: str = "new-team"
    owner: str = ""
    environment: str = "dev"
    cpu: int = 4
    cloud_budget: int = 1500
    token_budget: int = 5
    handles_phi: bool = False
    region: str = "westus2"


def _int(pattern: str, text: str) -> int | None:
    m = re.search(pattern, text, re.I)
    return int(m.group(1).replace(",", "")) if m else None


def rules(text: str) -> dict:
    out: dict = {}
    for pattern in (BEFORE_NOUN, AFTER_NOUN):
        names = [n.lower() for n in re.findall(pattern, text, re.I) if n.lower() not in NOT_NAMES]
        if names:
            out["team"] = names[0]
            break
    if m := re.search(r"[\w.+-]+@[\w-]+\.[\w.]*\w", text):
        out["owner"] = m.group(0).lower()
    if re.search(r"\bprod(uction)?\b", text, re.I):
        out["environment"] = "prod"
    elif re.search(r"\b(test|staging|qa)\b", text, re.I):
        out["environment"] = "test"
    elif re.search(r"\b(dev|sandbox|prototype)\b", text, re.I):
        out["environment"] = "dev"
    if (v := _int(r"(\d+)\s*(?:v?cpus?|cores?)\b", text)) is not None:
        out["cpu"] = v
    if (v := _int(r"\$\s?([\d,]+)", text)) is not None:
        out["cloud_budget"] = v
    if (v := _int(r"(\d+)\s*(?:m|million)\s+(?:ai\s+|llm\s+)?tokens", text)) is not None:
        out["token_budget"] = v
    if re.search(r"\b(phi|patient|clinical|clinician|medical|health records?)\b", text, re.I):
        out["handles_phi"] = not re.search(r"\bno (phi|patient)", text, re.I)
    for region in REGIONS:
        if region in text.lower().replace(" ", ""):
            out["region"] = region
    return out


def model_json(reply: str) -> dict:
    m = re.search(r"\{.*\}", reply, re.S)
    if not m:
        return {}
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def merge(text: str, proposed: dict) -> tuple[Spec, dict, list[str]]:
    """Rules win where they read the text; the model only fills gaps, and only with values the text supports."""
    found, spec, source, rejected = rules(text), Spec(), {}, []
    low = text.lower()
    nums = {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text)}
    for key in asdict(spec):
        if key in found:
            setattr(spec, key, found[key])
            source[key] = "request"
            continue
        source[key] = "default"
        value = proposed.get(key)
        if value in (None, "", False):
            continue
        ok = False
        if key in ("team", "owner") and isinstance(value, str):
            value = value.lower()
            ok = value in low and bool(re.fullmatch(r"[a-z][a-z0-9-]{2,30}" if key == "team" else r"[^@\s]+@[^@\s]+", value))
        elif key in ("cpu", "cloud_budget", "token_budget"):
            ok = type(value) is int and value in nums
        if ok:
            setattr(spec, key, value)
            source[key] = "model"
        else:
            rejected.append(f"{key}: model said {str(value)[:40]!r}, not supported by the request")
    return spec, source, rejected
