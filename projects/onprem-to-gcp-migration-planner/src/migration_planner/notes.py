"""Read owner notes for migration blockers. Rules give a floor; a model may only add flags,
and each flag it adds must quote the note word for word."""

from __future__ import annotations

import json
import re
from typing import Any

from . import llm

FLAGS: dict[str, dict[str, Any]] = {
    "hardcoded_ip": {"title": "Address hard-coded in config", "blocks": True,
                     "fix": "Replace the address with a Cloud DNS private zone name and redeploy before the wave."},
    "hardware_tie": {"title": "Tied to physical hardware", "blocks": True,
                     "fix": "Get a network licence from the vendor, or keep this host on premises over VPN."},
    "l2_dependency": {"title": "Needs layer 2 (broadcast or multicast)", "blocks": True,
                      "fix": "VPC networks do not carry multicast: configure clients with a DNS name, or keep it on premises."},
    "shared_storage": {"title": "Shared file system", "blocks": True,
                       "fix": "Move the share to Filestore in the same wave as every writer."},
    "db_extension": {"title": "Custom database code", "blocks": True,
                     "fix": "Cloud SQL cannot load custom UDFs: rewrite it, or run MySQL on Compute Engine."},
    "ip_allowlist": {"title": "Partners allow-list our public IP", "blocks": True,
                     "fix": "Reserve a static Cloud NAT and load balancer IP and send partners the change notice 3 weeks ahead."},
    "session_state": {"title": "Session state in local memory", "blocks": False,
                      "fix": "Move sessions to Memorystore before autoscaling."},
    "manual_step": {"title": "Manual operational step", "blocks": False,
                    "fix": "Script the step and put it in the runbook before cutover."},
    "unknown_owner": {"title": "No known owner", "blocks": False,
                      "fix": "Assign an owner or schedule retirement."},
}

PATTERNS = {
    "hardcoded_ip": r"\b(?:\d{1,3}\.){3}\d{1,3}\b|hard[- ]?coded (?:ip|address)",
    "hardware_tie": r"dongle|serial port|\bhsm card\b|passthrough",
    "l2_dependency": r"multicast|broadcast|same vlan|layer 2",
    "shared_storage": r"\bnfs\b|\bsmb\b|shared (?:drive|folder|disk|volume)",
    "db_extension": r"\budf\b|custom plugin|compiled .*extension",
    "ip_allowlist": r"(?:whitelist|allow-?list)[^.]*\bip\b|\bip\b[^.]*(?:whitelist|allow-?list)"
                    r"|only (?:accepts?|allows?|trusts?)\b[^.]*\bpublic (?:ip )?address",
    "session_state": r"sessions? [^.]*(?:local )?memory|sticky session"
                     r"|(?:log|sign) ?(?:in|on) again",
    "manual_step": r"by hand|manually",
    "unknown_owner": r"nobody (?:knows|remembers)|no owner|owner left",
}
NEGATION = re.compile(r"\b(?:no longer|removed|got rid of|we do not use|does not use|not any more)\b", re.I)


def rule_flags(note: str) -> list[dict[str, str]]:
    out = []
    for sentence in re.split(r"(?<=[.!?])\s+", note.strip()):
        if NEGATION.search(sentence):
            continue
        for flag, pat in PATTERNS.items():
            if re.search(pat, sentence, re.I) and flag not in [f["flag"] for f in out]:
                out.append({"flag": flag, "quote": sentence, "by": "rules"})
    return out


SYSTEM = (
    "Find cloud migration risks in a server note. Reply with a JSON list only, such as "
    '[{"flag":"manual_step","quote":"words copied from the note"}], or []. Flags: ' + ", ".join(FLAGS) + "."
)


def parse_model(text: str, note: str) -> tuple[list[dict[str, str]], int]:
    """Return (accepted flags, number rejected). Raises ValueError on unusable output."""
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise ValueError("no JSON list")
    items = json.loads(m.group(0))
    accepted, rejected = [], 0
    low = " ".join(note.lower().split())
    for it in items:
        flag, quote = (it.get("flag"), it.get("quote")) if isinstance(it, dict) else (None, None)
        q = " ".join(str(quote or "").lower().split()).strip(" .\"'")
        if flag in FLAGS and len(q) >= 6 and q in low:
            accepted.append({"flag": flag, "quote": str(quote), "by": "model"})
        else:
            rejected += 1
    return accepted, rejected


def read(note: str, use_llm: bool = False, visitor: str = "") -> dict[str, Any]:
    flags = rule_flags(note)
    source, rejected = "offline rules", 0
    if use_llm:
        try:
            reply = llm.chat(SYSTEM, "Note: " + note, visitor, max_tokens=90)
        except llm.LimitReached:
            reply, source = None, "offline rules (free model limit reached)"
        if reply is not None:
            try:
                extra, rejected = parse_model(reply.text, note)
                source = llm.source_label(reply)
                have = {f["flag"] for f in flags}
                for f in extra:
                    if f["flag"] not in have:
                        flags.append(f)
                        have.add(f["flag"])
                    else:
                        next(x for x in flags if x["flag"] == f["flag"])["by"] = "rules + model"
            except (ValueError, AttributeError):
                source = llm.source_label(reply, used_fallback=True)
        elif source == "offline rules":
            source = llm.source_label(None)
    return {"flags": [{**f, **FLAGS[f["flag"]]} for f in flags], "source": source, "rejected": rejected}
