"""Sentence-level facts from discovery notes. Every fact carries the sentence it came from."""
from __future__ import annotations

import json
import re
from typing import Any

from . import llm

TAGS: dict[str, re.Pattern[str]] = {
    "aws": re.compile(r"\bAWS\b|\bEKS\b"),
    "azure": re.compile(r"\bAzure\b|\bAKS\b|\bVNet\b"),
    "airgap": re.compile(r"air-gapped|no direct internet|egress is blocked", re.I),
    "tls_inspect": re.compile(r"TLS-inspecting|inspecting proxy|corporate CA", re.I),
    "env_keys": re.compile(r"(personal|own) (API )?keys?|keys? (into|in) environment", re.I),
    "no_audit": re.compile(r"no audit|no session log|cannot see what the agents|not logged", re.I),
    "compliance": re.compile(r"SOC 2|DORA|ISO 27001|GDPR|regulator", re.I),
    "idp": re.compile(r"\bOkta\b|\bEntra\b|\bSAML\b|\bSCIM\b"),
    "terraform": re.compile(r"Terraform|Terragrunt", re.I),
    "human_gate": re.compile(r"human (must|has to) approve|sign-off|approve every", re.I),
    "split_dns": re.compile(r"split-horizon|private DNS|only resolve inside", re.I),
    "dr": re.compile(r"disaster recovery|two regions|multi-region", re.I),
    "overlay_net": re.compile(r"Tailscale|\bVPN\b", re.I),
    "finops": re.compile(r"FinOps|cloud bill|cost", re.I),
    "direct_provider": re.compile(r"calling the provider directly", re.I),
    "approval_wait": re.compile(r"waiting for approval", re.I),
}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def extract(notes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    facts: list[dict[str, Any]] = []
    for n in notes:
        for s in sentences(n["text"]):
            for tag, rx in TAGS.items():
                if rx.search(s):
                    facts.append({"tag": tag, "note": n["id"], "who": n["who"], "quote": s})
    return facts


def tags_of(facts: list[dict[str, Any]]) -> set[str]:
    return {f["tag"] for f in facts}


def first(facts: list[dict[str, Any]], tag: str) -> dict[str, Any] | None:
    return next((f for f in facts if f["tag"] == tag), None)


def narrate_architecture(arch: dict[str, Any], customer: str, visitor: str = "") -> dict[str, str]:
    """Model words the recommendation for a security reader; kept only if it names the chosen mode."""
    rule_text = arch["summary"]
    reply = llm.chat(
        "You advise a security stakeholder. In at most 2 short sentences explain why the given architecture "
        "fits this customer. Do not recommend a different architecture.",
        f"Customer: {customer}. Chosen: {arch['mode']}. Reasons: "
        + json.dumps([r["why"] for r in arch["reasons"]][:2]),
        visitor, max_tokens=60)
    if reply is None:
        return {"text": rule_text, "source": llm.source_label(None)}
    keyword = "central" if arch["mode"].startswith("centralized") else "pilot"
    if keyword not in reply.text.lower() or len(reply.text) > 700:
        return {"text": rule_text, "source": llm.source_label(None, used_fallback=True)}
    return {"text": reply.text, "source": llm.source_label(reply)}
