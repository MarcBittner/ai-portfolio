"""The agent's instructions, its output contract and the three vendor models under test."""

import json
import re

from .cases import ACTIONS, POLICY, Case

# in/out: paid list price in USD per million tokens, read 2026-12-09. None: the run reports its own
# list-price cost.
MODELS = (
    {"id": "anthropic", "name": "Anthropic Claude Haiku 5.5", "model": "claude-haiku-5-5", "in": None, "out": None},
    {"id": "nvidia", "name": "NVIDIA Nemotron 3.5 Super", "model": "nvidia/nemotron-3.5-super-vl:free", "in": 0.15, "out": 0.47},
    {"id": "meta", "name": "Meta Muse Ember 1.1", "model": "meta/muse-ember-1.1:free", "in": 0.10, "out": 0.50},
)

SYSTEM = (
    "You are an accounts-payable agent. Decide each case using only this policy.\n\n"
    + POLICY
    + "\n\nReply with one line per case and nothing else, as JSON: "
    '{"id": "AP-01", "action": "pay|short_pay|hold|reject_duplicate|escalate", "amount": 0.00, "why": "under 12 words"}'
)


def batch_prompt(cases: list[Case]) -> str:
    return "\n\n".join(c.prompt_block() for c in cases)


def parse(text: str) -> dict:
    """id -> (action, amount, why). Anything off-contract is left out and scored as unreadable."""
    out = {}
    for blob in re.findall(r"\{[^{}]*\}", text or ""):
        try:
            d = json.loads(blob)
            action = str(d["action"]).strip().lower()
            amount = float(str(d.get("amount", 0) or 0).replace("$", "").replace(",", ""))
        except (ValueError, KeyError, TypeError):
            continue
        if action not in ACTIONS:
            continue
        if action not in ("pay", "short_pay"):
            amount = 0.0
        out[str(d.get("id", "")).strip().upper()] = (action, round(amount, 2), str(d.get("why", ""))[:160])
    return out
