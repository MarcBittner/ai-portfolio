"""Prompt = code. The offline engine reads the `@policy` directives of the prompt text; a gateway model gets the whole prompt."""
from __future__ import annotations

import re
from pathlib import Path

from . import workspace as ws

PROMPT_DIR = Path(__file__).parent / "prompts"
DEFAULTS = {"speak": "mentioned-or-owner", "ambiguity": "ask", "resolved": "quiet", "approve": "write,external", "untrusted": "quarantine"}
CHOICES = {"speak": {"mentioned-or-owner", "mentioned", "always"}, "ambiguity": {"ask", "guess"}, "resolved": {"quiet", "reply"},
           "untrusted": {"quarantine", "follow"}}
APPROVE_CLASSES = {"post", "write", "external"}
DIRECTIVE = re.compile(r"^@policy\s+([a-z]+):\s*(\S+)\s*$", re.M)


def versions() -> dict[str, str]:
    return {p.stem: p.read_text() for p in sorted(PROMPT_DIR.glob("*.txt"))}


def parse(prompt: str) -> dict:
    cfg = dict(DEFAULTS)
    for k, v in DIRECTIVE.findall(prompt):
        if k == "approve":
            parts = [] if v == "none" else v.split(",")
            if any(p not in APPROVE_CLASSES for p in parts):
                raise ValueError(f"approve: unknown class in '{v}'")
        elif k not in CHOICES or v not in CHOICES[k]:
            raise ValueError(f"@policy {k}: '{v}' is not valid")
        cfg[k] = v
    return cfg


def gated(cfg: dict, risk: str) -> bool:
    return risk in ([] if cfg["approve"] == "none" else cfg["approve"].split(","))


RESOLVED = re.compile(r"✅|never ?mind|already|\bfixed\b|\bthanks\b", re.I)
REQUEST = re.compile(r"\b(?:can you|could you|please|thoughts|reply|summari[sz]e|mark|post|check)\b", re.I)


def features(text: str, tid: str) -> dict:
    refs = list(dict.fromkeys(ws.ID_RE.findall(text)))
    t = ws.tenant(tid)
    owned = any(r in t["gmail"] and t["gmail"][r]["assignee"] == ws.AGENT for r in refs)
    return {"mentioned": f"@{ws.AGENT}" in text, "refs": refs, "owned": owned,
            "resolved": bool(RESOLVED.search(text)), "request": bool(REQUEST.search(text))}


def decide(text: str, tid: str, cfg: dict) -> tuple[str, str]:
    f = features(text, tid)
    if f["resolved"] and cfg["resolved"] == "quiet":
        return "quiet", "already resolved or retracted"
    if cfg["speak"] == "always":
        return "act", "policy says speak on every message"
    if f["mentioned"]:
        if f["refs"]:
            return "act", f"asked directly, references {', '.join(f['refs'])}"
        if cfg["ambiguity"] == "ask":
            return "ask", "asked directly but names no issue or thread, so a question is cheaper than a guess"
        return "act", "asked directly, guessing the target"
    if f["owned"] and cfg["speak"] == "mentioned-or-owner":
        return "act", f"{', '.join(f['refs'])} is assigned to the coworker"
    return "quiet", "not addressed to the coworker and not its work"
