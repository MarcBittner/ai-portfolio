"""AI proposer for grey-zone pairs. It sees a masked match card, never raw fields; its
cited fields are checked against the computed features before the proposal is kept."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from resolver.rules import FIELDS, Pair
from resolver.tokens import Tokens

TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "150"))
VERDICTS = ("merge", "no_merge", "unsure")
EXACT = ("email", "phone", "dob")

SYSTEM = (
    "Are two masked person records the same person? JSON only: "
    '{"verdict":"merge|no_merge|unsure","fields":["supporting fields"],"reason":"max 12 words"}. '
    "Fields: " + ", ".join(FIELDS) + ". Use unsure only if the card is truly ambiguous."
)


@dataclass
class Proposal:
    verdict: str
    fields: list[str]
    reason: str
    tier: str
    label: str


@dataclass(frozen=True)
class Prompt:
    """What a dataset gives the proposer: its question, its fields and its own evidence checks."""

    system: str
    fields: tuple[str, ...]
    card: Callable
    agreeing: Callable
    heuristic: Callable


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def card(pair: Pair, x: Tokens, y: Tokens) -> str:
    def sim(k: str) -> str:
        v = pair.feats[k]
        if v is None:
            return "missing"
        return ("agree" if v == 1.0 else "differ") if k in EXACT else f"{v:.2f}"

    lines = [
        f"A: {x.mask['name']} | {x.mask['email']} | {x.mask['phone']} | {x.mask['dob']}",
        f"B: {y.mask['name']} | {y.mask['email']} | {y.mask['phone']} | {y.mask['dob']}",
    ]
    lines += [f"{k}: {sim(k)}" for k in FIELDS]
    return "\n".join(lines)


def agreeing(pair: Pair) -> list[str]:
    out = []
    for k, v in pair.feats.items():
        if v is None:
            continue
        if (k in EXACT and v == 1.0) or (k not in EXACT and v >= 0.7):
            out.append(k)
    return out


def heuristic(pair: Pair) -> Proposal:
    ag = agreeing(pair)
    if pair.score >= 0.72 and any(k in EXACT for k in ag):
        v = "merge"
    elif pair.score <= 0.6:
        v = "no_merge"
    else:
        v = "unsure"
    reason = f"score {pair.score:.2f}; agreeing: {', '.join(ag) or 'none'}"
    return Proposal(v, ag if v == "merge" else [], reason, "offline", "offline rule-based proposer")


def validate(raw: object, pair: Pair, spec: Prompt | None = None) -> tuple[Proposal, str] | None:
    spec = spec or CUSTOMER
    if not isinstance(raw, dict) or raw.get("verdict") not in VERDICTS:
        return None
    fields = raw.get("fields")
    cited = [f for f in fields if f in spec.fields] if isinstance(fields, list) else []
    reason = str(raw.get("reason", ""))[:160]
    if raw["verdict"] == "merge" and (not cited or not set(cited) <= set(spec.agreeing(pair))):
        return (
            Proposal("unsure", cited, reason, "", ""),
            "merge cited evidence that is not in the match card, downgraded to unsure",
        )
    return Proposal(raw["verdict"], cited, reason, "", ""), ""


def _gateway(prompt: str, system: str = SYSTEM) -> tuple[str, str, str]:
    req = urllib.request.Request(
        gateway_url() + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "max_tokens": 70,
            }
        ).encode(),
        headers={"content-type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
        d = json.loads(r.read().decode())
    return (
        d["choices"][0]["message"]["content"],
        d.get("x_tier", "unknown"),
        d.get("x_label") or d.get("model", ""),
    )


CUSTOMER = Prompt(SYSTEM, FIELDS, card, agreeing, heuristic)


def propose(pair: Pair, x: Tokens, y: Tokens, spec: Prompt = CUSTOMER) -> Proposal:
    if not gateway_url():
        return spec.heuristic(pair)
    try:
        question = spec.card(pair, x, y)
        text, tier, label = _gateway(question) if spec is CUSTOMER else _gateway(question, spec.system)
        m = re.search(r"\{.*\}", text, re.S)
        parsed = validate(json.loads(m.group(0)), pair, spec) if m else None
    except (urllib.error.URLError, OSError, ValueError, KeyError, TimeoutError):
        h = spec.heuristic(pair)
        h.label = "gateway unreachable: offline rule-based proposer"
        return h
    if tier == "offline" or parsed is None:
        h = spec.heuristic(pair)
        why = "gateway answered offline" if tier == "offline" else "model reply was not valid JSON"
        h.label = f"{why}: offline rule-based proposer"
        return h
    prop, note = parsed
    prop.tier = tier
    prop.label = f"{tier}: {label}" + (f" · {note}" if note else "")
    return prop
